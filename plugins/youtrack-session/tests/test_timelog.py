import multiprocessing
import os
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import timelog  # noqa: E402

DAY = date(2026, 12, 1)


def read_lines(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().splitlines()


def _add_ten(directory):
    timelog.add_entry(directory, DAY, "ABC-123", 10, "")


class ReportDirTest(unittest.TestCase):
    def test_report_dir_default_and_env_override(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("YOUTRACK_SESSION_DIR", None)
            self.assertEqual(timelog.report_dir(), os.path.expanduser("~/youtrack-timereports"))
        with mock.patch.dict(os.environ, {"YOUTRACK_SESSION_DIR": "~/annat"}):
            self.assertEqual(timelog.report_dir(), os.path.expanduser("~/annat"))


class AddEntryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "rapporter")  # skapas av add_entry
        self.addCleanup(self.tmp.cleanup)

    def test_add_entry_creates_daily_file_with_header(self):
        path, total = timelog.add_entry(self.dir, DAY, "ABC-123", 60, "morgon")
        self.assertEqual(os.path.basename(path), "2026-12-01.csv")
        self.assertEqual(total, 60)
        self.assertEqual(read_lines(path), [
            "date;issue;minutes;hours;comment",
            "2026-12-01;ABC-123;60;1,00;morgon",
        ])

    def test_same_issue_same_day_is_merged_in_place(self):
        timelog.add_entry(self.dir, DAY, "ABC-123", 60, "")
        timelog.add_entry(self.dir, DAY, "DEF-002", 90, "")
        path, total = timelog.add_entry(self.dir, DAY, "ABC-123", 180, "")
        self.assertEqual(total, 240)
        self.assertEqual(read_lines(path)[1:], [
            "2026-12-01;ABC-123;240;4,00;",
            "2026-12-01;DEF-002;90;1,50;",
        ])

    def test_comments_joined_distinct(self):
        for c in ("a", "b", "a", ""):
            path, _ = timelog.add_entry(self.dir, DAY, "ABC-123", 5, c)
        self.assertEqual(read_lines(path)[1], '2026-12-01;ABC-123;20;0,33;"a; b"')

    def test_comment_with_semicolon_and_newline_roundtrips(self):
        timelog.add_entry(self.dir, DAY, "ABC-123", 5, "x;y\nz")
        path, total = timelog.add_entry(self.dir, DAY, "ABC-123", 5, "w")
        self.assertEqual(total, 10)
        lines = read_lines(path)
        self.assertEqual(len(lines), 2)
        self.assertIn('"x;y z; w"', lines[1])

    def test_different_days_go_to_different_files(self):
        p1, _ = timelog.add_entry(self.dir, DAY, "ABC-123", 5, "")
        p2, _ = timelog.add_entry(self.dir, date(2026, 12, 2), "ABC-123", 5, "")
        self.assertNotEqual(p1, p2)

    def test_parallel_adds_do_not_lose_updates(self):
        procs = [multiprocessing.Process(target=_add_ten, args=(self.dir,)) for _ in range(8)]
        for p in procs:
            p.start()
        for p in procs:
            p.join()
        _, total = timelog.add_entry(self.dir, DAY, "ABC-123", 0 + 10, "")
        self.assertEqual(total, 90)  # 8 x 10 + 10


class ParseDurationTest(unittest.TestCase):
    def test_formats(self):
        for text, minutes in [("2h30m", 150), ("45m", 45), ("1.5h", 90), ("1,5h", 90), ("90", 90)]:
            with self.subTest(text=text):
                self.assertEqual(timelog.parse_duration(text), minutes)

    def test_invalid_exits(self):
        for text in ("", "abc", "0"):
            with self.subTest(text=text), self.assertRaises(SystemExit):
                timelog.parse_duration(text)


if __name__ == "__main__":
    unittest.main()
