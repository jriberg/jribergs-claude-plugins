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


if __name__ == "__main__":
    unittest.main()
