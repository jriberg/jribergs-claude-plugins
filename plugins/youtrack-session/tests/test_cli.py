import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "..", "scripts", "log-time.py")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = {**os.environ, "YOUTRACK_SESSION_DIR": self.tmp.name}

    def run_cli(self, *args):
        return subprocess.run([sys.executable, CLI, *args], capture_output=True, text=True, env=self.env)

    def test_save_writes_daily_file_and_merges(self):
        r1 = self.run_cli("abc-123", "1h", "--date", "2026-12-01", "--comment", "morgon")
        r2 = self.run_cli("ABC-123", "3h", "--date", "2026-12-01")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertIn("totalt 240 min", r2.stdout)
        with open(os.path.join(self.tmp.name, "2026-12-01.csv"), encoding="utf-8") as fh:
            self.assertEqual(fh.read().splitlines()[1], "2026-12-01;ABC-123;240;4,00;morgon")

    def test_invalid_issue_and_date_exit_nonzero(self):
        self.assertNotEqual(self.run_cli("fel", "1h").returncode, 0)
        self.assertNotEqual(self.run_cli("ABC-1", "1h", "--date", "igår").returncode, 0)

    def transcript(self):
        path = os.path.join(self.tmp.name, "t.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            for typ, ts in (("user", "2026-12-01T10:00:00Z"), ("assistant", "2026-12-01T10:30:00Z")):
                fh.write(json.dumps({"type": typ, "timestamp": ts}) + "\n")
        return path

    def test_suggest_prints_line(self):
        r = self.run_cli("--suggest", "--session-id", "s1", "--date", "2026-12-01", "--transcript", self.transcript())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "FÖRSLAG 30 aktiv=30 loggat=0")

    def test_suggest_fails_without_transcript(self):
        r = self.run_cli("--suggest", "--session-id", "finns-inte", "--projects-dir", self.tmp.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("transkript", r.stderr.lower())

    def test_save_with_session_id_updates_ledger(self):
        t = self.transcript()
        r = self.run_cli("ABC-1", "20m", "--date", "2026-12-01", "--session-id", "s1")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli("--suggest", "--session-id", "s1", "--date", "2026-12-01", "--transcript", t)
        self.assertEqual(r.stdout.strip(), "FÖRSLAG 10 aktiv=30 loggat=20")


if __name__ == "__main__":
    unittest.main()
