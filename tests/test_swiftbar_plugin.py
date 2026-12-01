"""The SwiftBar plugin prints a title, a `---` line and one block per store; it reads files and never the network.
The menu's actions run through aso-run.sh; a rank sweep holds the machine's lock."""
import fcntl
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.helpers import ROOT, copy_store  # noqa: E402

from aso import ledger_ingest  # noqa: E402

SWIFTBAR = ROOT / "assets" / "swiftbar"
SCRIPTS = ["ios-aso-copilot.5m.sh", "aso-run.sh", "install.sh", "common.sh"]


def env_in(home: Path, **extra) -> dict:
    """A HOME of the test's own, and an `open` that does nothing, so no test touches the real menu bar."""
    bin_dir = home / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "open").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (bin_dir / "open").chmod(0o755)
    return {**os.environ, "HOME": str(home), "PATH": f"{bin_dir}:{os.environ['PATH']}", **extra}


def plugin(stores_file: Path, home: Path):
    done = subprocess.run(["/bin/bash", str(SWIFTBAR / "ios-aso-copilot.5m.sh")], capture_output=True, text=True,
                          env=env_in(home, ASO_STORES=str(stores_file)))
    return done.returncode, done.stdout.splitlines()


def action(home: Path, *args: str):
    done = subprocess.run(["/bin/bash", str(SWIFTBAR / "aso-run.sh"), *args], capture_output=True, text=True,
                          env=env_in(home), stdin=subprocess.DEVNULL, timeout=300)
    return done.returncode, done.stdout


class SwiftBarPluginTest(unittest.TestCase):
    def test_scripts_parse(self):
        for name in SCRIPTS:
            done = subprocess.run(["/bin/bash", "-n", str(SWIFTBAR / name)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, f"{name}: {done.stderr}")

    def test_no_stores_says_where_to_add_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, lines = plugin(Path(tmp) / "missing", Path(tmp))
            self.assertEqual(code, 0)
            self.assertEqual(lines[0], "ASO ?")
            self.assertEqual(lines[1], "---")
            self.assertIn("No stores yet", lines[2])

    def test_a_store_that_does_not_exist_is_named_and_the_title_is_not_all_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "stores"
            conf.write_text(f"# a comment\n{tmp}/nowhere/marketing", encoding="utf-8")       # no newline at the end
            code, lines = plugin(conf, Path(tmp))
            self.assertEqual(code, 0)
            self.assertEqual(lines[0], "ASO ?")
            self.assertTrue(any("store not found" in line for line in lines))

    def test_sample_store_shows_counts_sweep_date_links_and_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(Path(tmp) / "my apps")                                 # a space in the path
            (store / "config.md").write_text((store / "config.md").read_text(encoding="utf-8") +
                                             "**Pages repository**: git@github.com:owner/site.git\n", encoding="utf-8")
            conf = Path(tmp) / "stores"
            conf.write_text(f"{store}\n", encoding="utf-8")
            code, lines = plugin(conf, Path(tmp))
            self.assertEqual(code, 0)
            self.assertRegex(lines[0], r"^ASO( \d+| ✓)$")
            self.assertEqual(lines[1], "---")
            text = "\n".join(lines)
            self.assertRegex(text, r"\d+ due · \d+ not shipped")
            self.assertRegex(text, r"Last rank sweep: 20\d\d-\d\d-\d\d \(\d+ d ago\)")
            self.assertIn("Open dashboard | href=https://owner.github.io/site/", text)  # an SSH remote, no Pages path
            self.assertIn("Open store folder | href=file://", text)
            self.assertIn("my%20apps", text)
            self.assertNotIn("href=file:///" + str(Path(tmp)).lstrip("/") + "/my apps", text)
            self.assertIn("aso-run.sh", text)
            self.assertTrue((Path(tmp) / ".cache" / "ios-aso-copilot" / "swiftbar-last-run").exists())

    def test_a_running_sweep_is_shown_and_a_second_collect_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            conf = Path(tmp) / "stores"
            conf.write_text(f"{store}\n", encoding="utf-8")
            sweep = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "rank_audit.py"])
            try:
                self.assertEqual(plugin(conf, Path(tmp))[1][0], "ASO ⟳")
                code, out = action(Path(tmp), "collect", str(store))
                self.assertEqual(code, 3, out)
                self.assertIn("A sweep is already running", out)
            finally:
                sweep.kill()
                sweep.wait()


class ActionTest(unittest.TestCase):
    def test_a_missing_store_and_an_unknown_action_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(action(Path(tmp), "page", f"{tmp}/nowhere")[0], 2)
            store = copy_store(tmp)
            code, out = action(Path(tmp), "nonsense", str(store))
            self.assertEqual(code, 2)
            self.assertIn("usage:", out)

    def test_page_exports_builds_and_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = copy_store(tmp)
            code, out = action(Path(tmp), "page", str(store))
            self.assertEqual(code, 0, out[-800:])
            self.assertTrue((store / "public" / "index.html").is_file())
            self.assertIn("PASS clean", out)


class SweepLockTest(unittest.TestCase):
    def test_a_second_sweep_on_the_machine_is_refused_before_it_reads_anything(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}):
            lock = ledger_ingest.sweep_lock()
            lock.parent.mkdir(parents=True)
            with lock.open("w") as held:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with mock.patch.object(ledger_ingest, "_sweep") as sweep, self.assertRaises(SystemExit) as refused:
                    ledger_ingest.refresh(Path(tmp), "com.example.app", None, False, 3.0, Path(tmp) / "out")
                sweep.assert_not_called()
                self.assertIn("another rank sweep is running", str(refused.exception))
            with mock.patch.object(ledger_ingest, "_sweep", return_value=0) as sweep:      # released: the next one runs
                self.assertEqual(ledger_ingest.refresh(Path(tmp), "com.example.app", None, False, 3.0, Path(tmp) / "out"), 0)
                sweep.assert_called_once()


if __name__ == "__main__":
    unittest.main()
