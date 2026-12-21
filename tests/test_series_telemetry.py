"""In-app telemetry as a stored series: one closed week per query, rows with both totals, and the in_app family."""
import contextlib
import datetime as dt
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.helpers import copy_store  # noqa: E402

import pull_bigquery_telemetry as telemetry  # noqa: E402
from aso.dashboard import contract, export  # noqa: E402
from aso.store import read_csv  # noqa: E402

WEEK = dt.date(2026, 11, 2)
# as `bq --format=json` gives it: numbers arrive as text
DATA = {
    "funnel": {"total_users": "50", "step1_first_open": "40", "step5_media_swiped": "22", "step6_cleanup_completed": "18"},
    "compression": [{"media_type": "video", "initiated": "20", "completed": "15", "failed": "5", "total_gb_saved": "1.5"},
                    {"media_type": "Live Photo", "initiated": "0", "completed": "0", "failed": "0", "total_gb_saved": None}],
    "monetization": [{"entry_point": "onboarding", "paywall_views": "30", "paywall_users": "25", "purchase_attempts": "4",
                      "purchases_completed": "3", "buyers": "3"}],
}


def rows_by_metric(rows):
    return {(r["section"], r["metric"]): (r["numerator"], r["denominator"]) for r in rows}


def COVERED(project, dataset):
    """The tables hold every day from 2026-09-01 to 2026-11-13."""
    return dt.date(2026, 9, 1), dt.date(2026, 11, 13)


class Rows(unittest.TestCase):
    def test_one_row_per_number_with_both_totals_where_there_are_two(self):
        rows = telemetry.telemetry_rows(DATA, WEEK, "2026-11-10")
        found = rows_by_metric(rows)
        self.assertEqual(found[("funnel", "users")], (50, ""))
        self.assertEqual(found[("funnel", "first_open")], (40, ""))
        self.assertEqual(found[("funnel", "cleanup_completed")], (18, ""))
        self.assertEqual(found[("compression", "video_completed")], (15, ""))
        self.assertEqual(found[("compression", "video_completed_share")], (15, 20))
        self.assertEqual(found[("compression", "video_gb_saved")], (1.5, ""))
        self.assertEqual(found[("compression", "live_photo_completed_share")], (0, 0))
        self.assertNotIn(("compression", "live_photo_gb_saved"), found)          # the query gave none: no row, not a zero
        self.assertEqual(found[("monetization", "onboarding_buyers_share")], (3, 25))
        self.assertEqual({(r["week_start"], r["source"], r["captured"]) for r in rows}, {("2026-11-02", "bigquery", "2026-11-10")})
        self.assertEqual(set(rows[0]), set(telemetry.TELEMETRY_COLS))

    def test_an_empty_answer_gives_no_rows(self):
        self.assertEqual(telemetry.telemetry_rows({"funnel": {}, "compression": [], "monetization": []}, WEEK, "x"), [])


ACQUISITION = [{"src": "apple_ads", "users": "30", "trials": "3", "purchased": "2"},
               {"src": "organic", "users": "20", "trials": "1", "purchased": "1"}]


class Acquisition(unittest.TestCase):
    """New people by where they came from: Apple Ads (an AdServices campaign) or organic, with the trials and buyers."""

    def test_each_source_gets_counts_and_the_two_shares(self):
        found = rows_by_metric(telemetry.telemetry_rows(dict(DATA, acquisition=ACQUISITION), WEEK, "2026-11-10"))
        self.assertEqual(found[("acquisition", "apple_ads_users")], (30, ""))
        self.assertEqual(found[("acquisition", "apple_ads_user_share")], (30, 50))      # of everyone new that week
        self.assertEqual(found[("acquisition", "organic_trials")], (1, ""))
        self.assertEqual(found[("acquisition", "organic_purchased_share")], (1, 20))    # of that source's own people

    def test_a_source_nobody_came_from_is_a_zero_but_no_answer_is_no_row(self):
        only_ads = telemetry.telemetry_rows(dict(DATA, acquisition=ACQUISITION[:1]), WEEK, "x")
        self.assertEqual(rows_by_metric(only_ads)[("acquisition", "organic_users")], (0, ""))
        self.assertEqual(rows_by_metric(only_ads)[("acquisition", "organic_purchased_share")], (0, 0))
        self.assertFalse([r for r in telemetry.telemetry_rows(DATA, WEEK, "x") if r["section"] == "acquisition"])

    def test_a_week_nobody_new_came_in_is_a_week_of_zeros_so_it_is_not_asked_again(self):
        empty = rows_by_metric(telemetry.telemetry_rows(dict(DATA, acquisition=[]), WEEK, "x"))
        self.assertEqual(empty[("acquisition", "apple_ads_users")], (0, ""))
        self.assertEqual(empty[("acquisition", "organic_users")], (0, ""))

    def test_the_query_bounds_the_week_leaves_out_testflight_and_names_the_app(self):
        asked = []
        with mock.patch.object(telemetry, "run_bq_query", side_effect=lambda project, sql: asked.append(sql) or ACQUISITION):
            got = telemetry.acquisition_by_source("proj", "data", WEEK, dt.date(2026, 11, 8), bundle="com.example.App")
        self.assertEqual(got, ACQUISITION)
        sql = asked[0]
        self.assertIn("'20261102' AND '20261110'", sql)                  # the week plus the two days an attribution can land late
        self.assertIn("DATE '2026-11-08'", sql)                           # but a trial or a purchase counts only to the week's end
        self.assertIn("manual_install", sql)
        self.assertIn("n = 'firebase_campaign' AND LOWER(camp_source) = 'apple' AND LOWER(camp_medium) = 'search'", sql)
        self.assertNotIn("key = 'campaign'", sql)                            # a tagged link or another event is not an Apple ad
        self.assertIn("event_timestamp", sql)                                # two same-day events with equal values stay two events
        self.assertIn("app_info.id = 'com.example.App'", sql)
        with self.assertRaises(ValueError):
            telemetry.acquisition_by_source("proj", "data", WEEK, dt.date(2026, 11, 8), bundle="x' OR '1'='1")

    def test_the_real_run_asks_for_acquisition_and_the_bundle_in_config(self):
        asked = []

        def fake_bq(project, sql):
            asked.append(sql)
            return ACQUISITION if "firebase_campaign" in sql or "campaign" in sql else []
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            store = copy_store(tmp)
            (store / "metrics" / "telemetry.csv").unlink(missing_ok=True)
            with mock.patch.object(telemetry, "run_bq_query", side_effect=fake_bq), \
                    mock.patch.object(telemetry, "parse_config", return_value={"Firebase Bundle ID": "com.example.App"}):
                stored = telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), limit=1, days=COVERED)
            rows = read_csv(store / "metrics" / "telemetry.csv")
        self.assertEqual(stored, ["2026-11-02"])
        self.assertIn(("acquisition", "apple_ads_users"), {(r["section"], r["metric"]) for r in rows})
        self.assertTrue(any("app_info.id = 'com.example.App'" in sql for sql in asked))

    def test_a_week_stored_before_the_section_existed_gets_that_section_alone(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            store = copy_store(tmp)
            path = store / "metrics" / "telemetry.csv"
            path.unlink(missing_ok=True)
            telemetry.append_week(path, telemetry.telemetry_rows(DATA, WEEK, "2026-11-10"))         # an old week: no acquisition
            old_rows = [r for r in read_csv(path) if r["week_start"] == "2026-11-02"]
            full = mock.Mock(return_value=DATA)
            acq = mock.Mock(return_value=ACQUISITION)
            first = telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), limit=1, run=full, days=COVERED, acq=acq)
            second = telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), limit=1, run=full, days=COVERED, acq=acq)
            now = read_csv(path)
            sections = {(r["week_start"], r["section"]) for r in now}
        self.assertEqual(first, ["2026-11-02"])                          # 11-02 is the newest week, and it lacked the section
        self.assertEqual(second, ["2026-10-26"])                         # then the next week the store never held at all
        self.assertIn(("2026-11-02", "acquisition"), sections)
        self.assertEqual([r for r in now if r["week_start"] == "2026-11-02" and r["section"] != "acquisition"], old_rows)
        full.assert_called_once()                                        # the old week was not re-asked for what it holds
        self.assertEqual(acq.call_count, 2)                              # the backfill, and the new week's own section

    def test_a_week_whose_attribution_days_are_not_in_yet_is_stored_without_the_section_and_gets_it_later(self):
        full = mock.Mock(return_value=DATA)
        acq = mock.Mock(return_value=ACQUISITION)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            store = copy_store(tmp)
            path = store / "metrics" / "telemetry.csv"
            path.unlink(missing_ok=True)
            today = dt.date(2026, 11, 10)                                # the week of 11-02 ended on the 8th; the tables end on the 9th
            early = lambda project, dataset: (dt.date(2026, 9, 1), dt.date(2026, 11, 9))
            telemetry.store_weeks(store, "proj", "data", today, limit=1, run=full, days=early, acq=acq)
            before = {(r["week_start"], r["section"]) for r in read_csv(path)}
            acq.assert_not_called()
            later = telemetry.store_weeks(store, "proj", "data", today, limit=1, run=full, days=COVERED, acq=acq)
            after = {(r["week_start"], r["section"]) for r in read_csv(path)}
        self.assertNotIn(("2026-11-02", "acquisition"), before)
        self.assertIn(("2026-11-02", "funnel"), before)
        self.assertEqual(later, ["2026-11-02"])
        self.assertIn(("2026-11-02", "acquisition"), after)
        full.assert_called_once()


class BundleId(unittest.TestCase):
    def test_blank_template_and_todo_mean_every_app(self):
        for text in (None, "", "   ", "<app bundle id>", "TODO", "todo"):
            self.assertIsNone(telemetry.bundle_id(text))

    def test_an_identifier_is_kept_and_backticks_are_dropped(self):
        self.assertEqual(telemetry.bundle_id("com.example.App"), "com.example.App")
        self.assertEqual(telemetry.bundle_id("`com.example.App`"), "com.example.App")

    def test_anything_else_is_refused(self):
        for text in ("com.example.App (optional; restricts the read)", "x' OR '1'='1", "<com.example.app>"):
            with self.assertRaises(ValueError):
                telemetry.bundle_id(text)

    def test_the_weekly_run_says_so_and_stops_instead_of_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
            store = copy_store(tmp)
            with mock.patch.object(telemetry, "parse_config", return_value={"Firebase Bundle ID": "com.x (optional)"}), \
                    mock.patch.object(telemetry, "run_bq_query") as bq:
                stored = telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), days=COVERED)
        self.assertEqual(stored, [])
        bq.assert_not_called()
        self.assertIn("Firebase Bundle ID", said.getvalue())

    def test_a_blank_bundle_in_config_asks_for_every_app(self):
        asked = []
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            store = copy_store(tmp)
            (store / "metrics" / "telemetry.csv").unlink(missing_ok=True)
            with mock.patch.object(telemetry, "run_bq_query", side_effect=lambda project, sql: asked.append(sql) or []), \
                    mock.patch.object(telemetry, "parse_config", return_value={"Firebase Bundle ID": ""}):
                telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), limit=1, days=COVERED)
        self.assertTrue(asked)
        self.assertFalse(any("app_info.id" in sql for sql in asked))

    def test_the_app_limits_every_weekly_query_not_only_acquisition(self):
        asked = []
        with mock.patch.object(telemetry, "run_bq_query", side_effect=lambda project, sql: asked.append(sql) or []):
            telemetry.analyze_telemetry("proj", "data", start=WEEK, end=dt.date(2026, 11, 8), bundle="com.example.App")
        self.assertEqual(len(asked), 4)
        for sql in asked:
            self.assertIn("app_info.id = 'com.example.App'", sql)
            self.assertIn('_TABLE_SUFFIX BETWEEN "20261102" AND "20261108"', sql)


class AcquisitionFailure(unittest.TestCase):
    def test_a_failing_acquisition_query_does_not_hold_back_the_in_app_rows(self):
        full = mock.Mock(return_value=DATA)
        acq = mock.Mock(side_effect=RuntimeError("column missing"))
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
            store = copy_store(tmp)
            path = store / "metrics" / "telemetry.csv"
            path.unlink(missing_ok=True)
            stored = telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), limit=2, run=full, days=COVERED, acq=acq)
            sections = {(r["week_start"], r["section"]) for r in read_csv(path)}
        self.assertEqual(stored, ["2026-11-02", "2026-10-26"])           # the run goes on to the next week
        self.assertIn(("2026-11-02", "funnel"), sections)
        self.assertNotIn(("2026-11-02", "acquisition"), sections)
        self.assertIn("column missing", said.getvalue())


class Queries(unittest.TestCase):
    def run_with(self, **window):
        asked = []
        with mock.patch.object(telemetry, "run_bq_query", side_effect=lambda project, sql: asked.append(sql) or []):
            data = telemetry.analyze_telemetry("proj", "data", **window)
        return asked, data

    def test_a_week_is_asked_for_by_its_own_bounds(self):
        asked, data = self.run_with(start=WEEK, end=dt.date(2026, 11, 8))
        self.assertEqual(len(asked), 4)                                           # overview, funnel, compression, monetization
        for sql in asked:
            self.assertIn('_TABLE_SUFFIX BETWEEN "20261102" AND "20261108"', sql)
            self.assertNotIn("CURRENT_DATE", sql)
        self.assertEqual(sorted(data), ["activity", "compression", "funnel", "monetization", "overview", "retention"])

    def test_the_old_window_still_works(self):
        asked, _ = self.run_with(days=30)
        self.assertEqual(len(asked), 6)
        self.assertIn("CURRENT_DATE", asked[0])


class StoreWeeks(unittest.TestCase):
    def test_closed_weeks_not_yet_stored_newest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            (store / "metrics" / "telemetry.csv").unlink(missing_ok=True)
            asked = []

            def fake(project, dataset, days=0, start=None, end=None):
                asked.append((start.isoformat(), end.isoformat()))
                return DATA

            today = dt.date(2026, 11, 14)
            with contextlib.redirect_stdout(io.StringIO()):
                first = telemetry.store_weeks(store, "proj", "data", today, limit=2, run=fake, days=COVERED)
                second = telemetry.store_weeks(store, "proj", "data", today, limit=2, run=fake, days=COVERED)
            self.assertEqual(first, ["2026-11-02", "2026-10-26"])                  # the week of 11-09 is still open
            self.assertEqual(second, ["2026-10-19", "2026-10-12"])
            self.assertEqual(asked[0], ("2026-11-02", "2026-11-08"))
            self.assertEqual(len({r["week_start"] for r in read_csv(store / "metrics" / "telemetry.csv")}), 4)

    def test_a_failed_week_stops_the_run_and_keeps_what_was_stored(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            (store / "metrics" / "telemetry.csv").unlink(missing_ok=True)
            calls = []

            def fake(project, dataset, days=0, start=None, end=None):
                calls.append(start)
                if len(calls) == 2:
                    raise RuntimeError("quota")
                return DATA

            with contextlib.redirect_stdout(io.StringIO()) as said:
                stored = telemetry.store_weeks(store, "proj", "data", dt.date(2026, 11, 14), limit=5, run=fake, days=COVERED)
            self.assertEqual(stored, ["2026-11-02"])
            self.assertIn("2026-10-26", said.getvalue())
            self.assertIn("quota", said.getvalue())


class WeeksTheTablesCover(unittest.TestCase):
    """A week before the first daily events table has no data, which is not a week of zeros; a week the tables cover
    only in part is not a week either. Only weeks the tables hold whole are asked for, back to the first of them."""

    def weeks(self, first, last, today=dt.date(2026, 11, 14), **more):
        asked = []

        def fake(project, dataset, days=0, start=None, end=None):
            asked.append(start.isoformat())
            return {"funnel": {"total_users": 3}}
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
            store = copy_store(tmp)
            (store / "metrics" / "telemetry.csv").unlink(missing_ok=True)
            stored = telemetry.store_weeks(store, "proj", "data", today, run=fake, days=lambda p, d: (first, last), **more)
        return stored, asked, said.getvalue()

    def test_back_to_the_first_whole_week_and_no_further(self):
        stored, asked, _ = self.weeks(dt.date(2026, 9, 10), dt.date(2026, 11, 11))       # the first table is a Thursday
        self.assertEqual(stored, ["2026-11-02", "2026-10-26", "2026-10-19", "2026-10-12", "2026-10-05", "2026-09-28",
                                  "2026-09-21", "2026-09-14"])
        self.assertEqual(asked, stored)                                                    # 09-07 is held only in part

    def test_a_week_the_tables_have_not_reached_the_end_of_waits(self):
        stored, _, _ = self.weeks(dt.date(2026, 9, 14), dt.date(2026, 11, 7))             # tables end on a Saturday
        self.assertEqual(stored[0], "2026-10-26")
        self.assertEqual(stored[-1], "2026-09-14")                                         # a first table on a Monday counts

    def test_no_tables_asks_for_nothing_and_says_so(self):
        stored, asked, said = self.weeks(None, None)
        self.assertEqual((stored, asked), ([], []))
        self.assertIn("no daily events table", said)

    def test_the_table_days_are_read_from_the_table_names(self):
        answer = [{"first": "events_20260910", "last": "events_20261111"}]
        self.assertEqual(telemetry.table_days("proj", "data", query=lambda project, sql: answer),
                         (dt.date(2026, 9, 10), dt.date(2026, 11, 11)))
        self.assertEqual(telemetry.table_days("proj", "data", query=lambda project, sql: [{"first": None, "last": None}]), (None, None))
        self.assertEqual(telemetry.table_days("proj", "data", query=lambda project, sql: []), (None, None))


class Family(unittest.TestCase):
    def test_in_app_family(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            path = store / "metrics" / "telemetry.csv"
            path.unlink(missing_ok=True)
            self.assertEqual(self.in_app(store)["unavailable"]["code"], "no_source")
            telemetry.append_week(path, telemetry.telemetry_rows(DATA, WEEK, "2026-11-10"))
            family = self.in_app(store)
            self.assertEqual((family["source"], family["fetched_at"]), ("bigquery", "2026-11-10"))
            figures = family["figures"]
            self.assertEqual(figures["funnel.first_open"], {"value": 40})
            self.assertEqual(figures["compression.video_completed_share"], {"value": 0.75, "numerator": 15, "denominator": 20})
            self.assertEqual(figures["compression.video_gb_saved"], {"value": 1.5})
            self.assertEqual(figures["compression.live_photo_completed_share"]["unavailable"]["code"], "no_data")
            self.assertEqual(self.in_app(store, "2026-10-26")["unavailable"]["code"], "no_data")   # stored, not that week
            catalog = contract.load_catalog()
            for name, obj in export.build_all(store, dt.date(2026, 11, 14))[0].items():
                self.assertEqual(contract.validate(name, contract.canonical(obj), catalog), [])

    def test_more_completed_than_started_is_no_share(self):
        odd = dict(DATA, compression=[{"media_type": "image", "initiated": "100", "completed": "1481", "failed": "0",
                                       "total_gb_saved": "2"}])                 # an older app version sent no `initiated`
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            path = store / "metrics" / "telemetry.csv"
            path.unlink(missing_ok=True)
            telemetry.append_week(path, telemetry.telemetry_rows(odd, WEEK, "2026-11-10"))
            figures = self.in_app(store)["figures"]
            self.assertEqual(figures["compression.image_completed_share"]["unavailable"]["code"], "no_data")
            self.assertEqual((figures["compression.image_initiated"], figures["compression.image_completed"]),
                             ({"value": 100}, {"value": 1481}))                  # the counts stay; only the 1481% goes
            catalog = contract.load_catalog()
            for name, obj in export.build_all(store, dt.date(2026, 11, 14))[0].items():
                self.assertEqual(contract.validate(name, contract.canonical(obj), catalog), [])

    def in_app(self, store, week="2026-11-02"):
        return export.build_all(store, dt.date(2026, 11, 14))[0][f"week/{week}.json"]["families"]["in_app"]


if __name__ == "__main__":
    unittest.main()
