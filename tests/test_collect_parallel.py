"""The collection pass runs its independent sources at the same time, and still reads top to bottom."""
import argparse
import contextlib
import io
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.helpers import copy_store  # noqa: E402

import pull_funnel  # noqa: E402
from aso.commands import collect, cycle  # noqa: E402

WAIT = 5        # seconds a test waits for the other threads before it calls the run sequential


def run(stages, jobs):
    with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()):
        clean = cycle.run_stages(stages, jobs)
    return clean, said.getvalue()


class Stages(unittest.TestCase):
    def test_they_run_at_the_same_time(self):
        together = threading.Barrier(3, timeout=WAIT)        # passes only if all three are inside a stage at once

        def stage():
            together.wait()
            print("  read")
            return True
        clean, said = run([("One", stage), ("Two", stage), ("Three", stage)], jobs=3)
        self.assertEqual(clean, [True, True, True])
        self.assertEqual(said.count("  read"), 3)

    def test_the_output_is_in_stage_order_whichever_finishes_first(self):
        second_done = threading.Event()

        def slow():
            second_done.wait(WAIT)
            print("  the slow one")
            return True

        def fast():
            print("  the fast one")
            second_done.set()
            return True
        _, said = run([("Slow", slow), ("Fast", fast)], jobs=2)
        self.assertEqual([line for line in said.splitlines() if line.strip()],
                         ["▶ [1/2] Slow...", "  the slow one", "▶ [2/2] Fast...", "  the fast one"])

    def test_a_stage_that_breaks_says_why_and_the_others_finish(self):
        def broken():
            raise RuntimeError("the source is down\nand a traceback nobody reads")
        clean, said = run([("Broken", broken), ("Fine", lambda: print("  fine") or True)], jobs=2)
        self.assertEqual(clean, [False, True])
        self.assertIn("⚠️ Broken failed: the source is down", said)
        self.assertNotIn("traceback nobody reads", said)
        self.assertIn("  fine", said)

    def test_one_job_runs_them_in_order_and_prints_as_it_goes(self):
        seen = []

        def stage(name):
            def body():
                seen.append((name, threading.current_thread() is threading.main_thread()))
                return True
            return body
        run([("A", stage("a")), ("B", stage("b")), ("C", stage("c"))], jobs=1)
        self.assertEqual(seen, [("a", True), ("b", True), ("c", True)])


class ThePlan(unittest.TestCase):
    def plan(self, **flags):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            args = argparse.Namespace(store=str(store), skip_pull=False, skip_ga=False, skip_rc=False, ranks=False, jobs=6)
            vars(args).update(flags)
            together, after = cycle.stage_plan(args, store, {"app_id": "1000000001", "brand": "tidepool", "version": "1.0.0",
                                                             "ga4_property_id": None, "rc_project_id": None})
            return [title for title, _ in together], [title for title, _ in after]

    def test_the_sources_run_together_and_the_ledger_report_after_them(self):
        together, after = self.plan()
        self.assertEqual(len(together), 7)
        self.assertEqual(len(after), 1)
        self.assertIn("Ledger", after[0])
        self.assertFalse(any("Rank Sweep" in title for title in together))

    def test_the_rank_sweep_joins_them_when_asked(self):
        together, after = self.plan(ranks=True)
        self.assertEqual(len(together), 8)
        self.assertTrue(any("Rank Sweep" in title for title in together))
        self.assertIn("Ledger", after[0])              # the report reads the sweep: it waits for it

    def test_a_sweep_needs_the_bundle_id_from_the_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            with contextlib.redirect_stdout(io.StringIO()) as said, \
                    mock.patch.object(cycle.subprocess, "Popen", side_effect=AssertionError("must not run")):
                self.assertFalse(cycle.stage_ranks(store))
            self.assertIn("Bundle ID", said.getvalue())


class RunRecord(unittest.TestCase):
    """A pass leaves a manifest and holds a lock: a surprising diff can be traced, and two writers do not overlap."""

    def collect(self, store, stages):
        args = argparse.Namespace(store=str(store), jobs=2)
        with mock.patch.object(cycle, "stage_plan", return_value=(stages, [])), \
                contextlib.redirect_stdout(io.StringIO()) as said:
            return cycle.cmd_cycle(args), said.getvalue()

    def test_a_manifest_names_the_stages_and_the_rows_they_added(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            target = store / "metrics" / "markets.csv"
            before = target.read_text(encoding="utf-8").count("\n")

            def adds_rows():
                with target.open("a", encoding="utf-8") as fh:
                    fh.write("x\ny\n")
                return True
            self.collect(store, [("Adds", adds_rows), ("Fails", lambda: False)])
            manifests = list((store / "runs").glob("*.json"))
            self.assertEqual(len(manifests), 1)
            run = json.loads(manifests[0].read_text(encoding="utf-8"))
            self.assertEqual([(s["stage"], s["status"]) for s in run["stages"]], [("Adds", "clean"), ("Fails", "needs a look")])
            self.assertEqual(run["rows_added"], {"metrics/markets.csv": 2})
            self.assertIn("metrics/markets.csv", run["files_touched"])
            self.assertEqual(run["ended"], "finished")
            self.assertGreater(before, 0)
            self.assertFalse((store / ".lock").exists())          # released at the end

    def test_a_second_pass_is_refused_while_the_lock_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            (store / ".lock").write_text("pid 1 since 2026-11-16T00:00:00Z", encoding="utf-8")
            ran = []
            code, said = self.collect(store, [("Never", lambda: ran.append(1) or True)])
            self.assertEqual(code, 1)
            self.assertIn("REFUSED collect", said)
            self.assertEqual(ran, [])
            self.assertTrue((store / ".lock").exists())           # not ours to remove
            self.assertFalse((store / "runs").exists())

    def test_a_stage_that_raises_still_releases_the_lock(self):
        def boom():
            raise RuntimeError("down")
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            self.collect(store, [("Boom", boom)])
            self.assertFalse((store / ".lock").exists())
            self.assertIn('"failed"', next((store / "runs").glob("*.json")).read_text(encoding="utf-8"))

    def test_a_failure_while_the_lock_is_set_up_does_not_leave_it_behind(self):
        from aso.run_record import Run
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            with mock.patch("aso.run_record._state", side_effect=PermissionError("denied")):
                with self.assertRaises(PermissionError):
                    Run(store, "collect").__enter__()
            self.assertFalse((store / ".lock").exists())

    def test_two_passes_in_the_same_instant_keep_both_manifests(self):
        from aso.run_record import Run
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            first, second = Run(store, "collect"), Run(store, "collect")
            second.started = first.started
            self.assertNotEqual(first.write(), second.write())
            self.assertEqual(len(list((store / "runs").glob("*.json"))), 2)

    def test_a_planned_stage_that_never_ran_is_named_in_the_manifest(self):
        import json
        from aso.run_record import Run
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            record = Run(store, "collect")
            first, _second = record.stages_of([("First", lambda: True), ("Second", lambda: True)])
            first[1]()                                                       # the pass dies before Second starts
            run = json.loads(record.write().read_text(encoding="utf-8"))
            self.assertEqual([(s["stage"], s["status"]) for s in run["stages"]], [("First", "clean"), ("Second", "not run")])

    def test_a_missing_store_is_refused_before_any_lock_is_taken(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "nothing-here"
            with self.assertRaises(SystemExit):
                self.collect(empty, [("Never", lambda: True)])
            self.assertFalse(empty.exists())
            bare = Path(tmp) / "bare"
            bare.mkdir()                                       # a folder with no config.md
            with self.assertRaises(SystemExit):
                self.collect(bare, [("Never", lambda: True)])
            self.assertEqual(list(bare.iterdir()), [])


class FunnelCache(unittest.TestCase):
    """The daily reports are immutable once published: the skill's collector keeps them per app and asks only for
    the days it does not hold, so a pass after the first takes minutes."""

    def test_the_skills_collector_resumes_in_one_folder_per_app(self):
        own = collect.SKILL_DIR / "scripts" / "pull_funnel.py"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}):
            store = copy_store(tmp)
            first, raw1, _ = collect.prepare_funnel_pull(own, store, "1000000001")
            second, raw2, _ = collect.prepare_funnel_pull(own, store, "1000000001")
            _, other, _ = collect.prepare_funnel_pull(own, store, "2000000002")
            self.assertEqual(raw1, raw2)
            self.assertEqual(raw1, Path(tmp).resolve() / "ios-aso-copilot" / "funnel" / "1000000001")
            self.assertNotEqual(raw1, other)                # two projects never share a folder
            self.assertIn("--resume", first)
            self.assertEqual(first, second)

    def test_the_three_reports_are_asked_for_at_once(self):
        together = threading.Barrier(3, timeout=WAIT)

        def fetch(request_id, report, raw_dir, prefix, **_):
            together.wait()
            return [], 0, 0, None
        with tempfile.TemporaryDirectory() as tmp:
            argv = ["pull_funnel.py", "--app", "1000000001", "--out", tmp, "--raw-dir", str(Path(tmp) / "raw")]
            with mock.patch.object(pull_funnel, "request_and_reports", return_value=("req", {})), \
                    mock.patch.object(pull_funnel, "snapshot_reports", return_value=None), \
                    mock.patch.object(pull_funnel, "fetch_report", side_effect=fetch), mock.patch.object(sys, "argv", argv), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as said:
                pull_funnel.main()
            self.assertNotIn("Partial funnel stage", said.getvalue())      # no thread timed out waiting for the others

    def test_a_folder_left_by_an_older_request_starts_over_and_another_apps_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            pull_funnel.save_manifest(raw, {"app_id": "1000000001", "request_id": "old", "reports": {"r14": {"x": ["y"]}}})
            self.assertEqual(pull_funnel.load_manifest(raw, "new", app_id="1000000001"),
                             {"app_id": "1000000001", "request_id": "new", "reports": {}})
            with self.assertRaises(RuntimeError):
                pull_funnel.load_manifest(raw, "old", app_id="2000000002")


if __name__ == "__main__":
    unittest.main()


class WhereTheFetchSettingsComeFrom(unittest.TestCase):
    """A project names its own credentials in its config.md; when that file is not on this machine, the machine's
    own settings are used rather than a path that leads nowhere."""

    def test_the_projects_own_file_wins_when_it_exists(self):
        from aso.store import credentials_path
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp) / "key.json"
            key.write_text("{}", encoding="utf-8")
            self.assertEqual(credentials_path(str(key), {"GOOGLE_APPLICATION_CREDENTIALS": "/global.json"}), (str(key), ""))

    def test_a_named_file_that_is_missing_falls_back_to_the_machines_settings_and_says_so(self):
        from aso.store import credentials_path
        path, said = credentials_path("/nowhere/app-adc.json", {"GOOGLE_APPLICATION_CREDENTIALS": "/global.json"})
        self.assertEqual(path, "/global.json")
        self.assertIn("/nowhere/app-adc.json", said)
        path, said = credentials_path("/nowhere/app-adc.json", {})
        self.assertIsNone(path)              # the client library then looks for gcloud's application-default login
        self.assertIn("gcloud auth application-default login", said)

    def test_nothing_named_is_not_a_warning(self):
        from aso.store import credentials_path
        self.assertEqual(credentials_path("", {}), (None, ""))


class TheLatestObservation(unittest.TestCase):
    """History can be ingested after the fact, so the last line of ranks.csv is not always a key's newest read."""

    def test_a_key_is_retried_by_its_newest_day_not_its_last_line(self):
        from aso.ledger_ingest import refresh_basket
        rows = [{"date": "2026-11-02", "market": "us", "keyword": "tide times", "group": "target", "status": "error"},
                {"date": "2026-11-02", "market": "us", "keyword": "moon phase", "group": "asa-observed", "status": "ok"},
                {"date": "2026-08-26", "market": "us", "keyword": "tide times", "group": "target", "status": "ok"}]   # backfilled later
        basket, groups = refresh_basket(rows, None, failed_only=True)
        self.assertEqual(basket, {"us": ["tide times"]})
        self.assertEqual(groups[("us", "moon phase")], "asa-observed")
        self.assertEqual(refresh_basket(rows, {"ua"}, failed_only=False)[0], {})
        self.assertEqual(refresh_basket(rows, None, failed_only=False)[0], {"us": ["tide times", "moon phase"]})


class TheFunnelDigest(unittest.TestCase):
    """A history pull records every week it holds on one day. The digest shows one week, the newest."""

    def test_it_shows_the_newest_week_and_not_all_of_them(self):
        header = "week_start,segment,impressions,product_page_views,downloads,trial_starts,recorded\n"
        weeks = "".join(f"{week},all,{n},{n // 4},{n // 8},,2026-11-14\n"
                        for n, week in ((250, "2026-09-07"), (500, "2026-10-26"), (900, "2026-11-09")))
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp)
            (store / "metrics").mkdir()
            (store / "metrics" / "weekly.csv").write_text(header + weeks, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as said:
                cycle.funnel_digest(store, today=cycle.dt.date(2026, 11, 15))
        out = said.getvalue()
        self.assertIn("week of 2026-11-09", out)
        self.assertIn("900", out)
        self.assertNotIn("2026-09-07", out)
        self.assertNotIn("250", out)


class TheGaFailure(unittest.TestCase):
    def test_a_traceback_is_one_line_with_the_error_that_ended_it(self):
        trace = ("Traceback (most recent call last):\n  File \"pull_ga.py\", line 9, in <module>\n    main()\n"
                 "google.api_core.exceptions.ServiceUnavailable: DNS query cancelled\n")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(cycle, "run_cmd", return_value=(1, "", trace)):
            with contextlib.redirect_stdout(io.StringIO()) as said:
                cycle.stage_ga(Path(tmp), {"ga4_property_id": "1"}, False)
        out = said.getvalue()
        self.assertIn("GA4 pull failed: google.api_core.exceptions.ServiceUnavailable: DNS query cancelled", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(out.count("\n"), 1)


class TheCashflowDigest(unittest.TestCase):
    """A digest that cannot be shown says so: one that stops half way and is silent reads as a complete one."""

    def digest(self, snapshot):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            (store / "metrics" / "revenuecat_latest.json").write_text(snapshot, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as said:
                cycle.cashflow_digest(store)
            return said.getvalue()

    def test_a_flight_without_its_fields_is_said(self):
        out = self.digest('{"captured_at": "2026-11-14T08:00:00Z", "overview": {"mrr": {"value": 16}}, '
                          '"windows": {}, "flight_evaluations": [{"name": "one"}]}')
        self.assertIn("CASHFLOW DIGEST", out)                      # what could be shown was shown
        self.assertIn("⚠️ cashflow digest", out)
        self.assertIn("KeyError", out)

    def test_a_file_that_is_not_json_is_said(self):
        self.assertIn("⚠️ cashflow digest", self.digest("{not json"))

    def test_a_whole_snapshot_prints_without_a_warning(self):
        self.assertNotIn("⚠️", self.digest('{"captured_at": "2026-11-14T08:00:00Z", "overview": {}, "windows": {}}'))
