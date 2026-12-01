import json
import multiprocessing
import os
import sys
import tempfile
import unittest
from datetime import date, timezone
from zoneinfo import ZoneInfo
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

    def _write(self, text):
        os.makedirs(self.dir, exist_ok=True)
        path = os.path.join(self.dir, "2026-12-01.csv")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_hand_edited_file_without_header_keeps_first_row(self):
        path = self._write("2026-12-01;XYZ-1;30;0,50;\n")
        timelog.add_entry(self.dir, DAY, "ABC-123", 5, "")
        self.assertIn("2026-12-01;XYZ-1;30;0,50;", read_lines(path))

    def test_malformed_rows_are_preserved_and_do_not_crash(self):
        path = self._write("date;issue;minutes;hours;comment\nkort;rad\n2026-12-01;XYZ-1;abc;0;\n")
        _, total = timelog.add_entry(self.dir, DAY, "ABC-123", 5, "")
        lines = read_lines(path)
        self.assertEqual(total, 5)
        self.assertIn("kort;rad", lines)
        self.assertIn("2026-12-01;XYZ-1;abc;0;", lines)

    def test_existing_lowercase_issue_is_merged(self):
        path = self._write("date;issue;minutes;hours;comment\n2026-12-01;abc-123;60;1,00;\n")
        _, total = timelog.add_entry(self.dir, DAY, "ABC-123", 30, "")
        self.assertEqual(total, 90)
        self.assertEqual(read_lines(path)[1:], ["2026-12-01;ABC-123;90;1,50;"])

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


def write_transcript(directory, entries, name="t.jsonl"):
    """entries: [(typ, 'YYYY-MM-DDTHH:MM:SSZ')] eller rå strängar."""
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as fh:
        for e in entries:
            if isinstance(e, str):
                fh.write(e + "\n")
            else:
                fh.write(json.dumps({"type": e[0], "timestamp": e[1]}) + "\n")
    return path


class ActiveMinutesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.addCleanup(self.tmp.cleanup)

    def active(self, entries, day=DAY, tz=timezone.utc):
        return timelog.active_minutes(write_transcript(self.dir, entries), day, tz=tz)

    def test_gaps_up_to_45_min_count(self):
        e = [("user", "2026-12-01T09:00:00Z"), ("assistant", "2026-12-01T09:30:00Z"), ("user", "2026-12-01T10:15:00Z")]
        self.assertEqual(self.active(e), 75)

    def test_gaps_over_45_min_do_not_count(self):
        e = [("user", "2026-12-01T09:00:00Z"), ("assistant", "2026-12-01T09:10:00Z"),
             ("user", "2026-12-01T11:00:00Z"), ("assistant", "2026-12-01T11:05:00Z")]
        self.assertEqual(self.active(e), 15)

    def test_interval_is_clipped_to_day(self):
        e = [("user", "2026-12-01T23:50:00Z"), ("assistant", "2026-12-02T00:20:00Z")]
        self.assertEqual(self.active(e, DAY), 10)
        self.assertEqual(self.active(e, date(2026, 12, 2)), 20)

    def test_day_uses_local_timezone(self):
        e = [("user", "2026-12-01T23:30:00Z"), ("assistant", "2026-12-01T23:50:00Z")]
        sthlm = ZoneInfo("Europe/Stockholm")  # 00:30-00:50 den 2 dec
        self.assertEqual(self.active(e, DAY, tz=sthlm), 0)
        self.assertEqual(self.active(e, date(2026, 12, 2), tz=sthlm), 20)

    def test_ignores_noise(self):
        e = [("user", "2026-12-01T09:00:00Z"), ("attachment", "2026-12-01T09:10:00Z"),
             "inte json", "", json.dumps({"type": "user"}),
             json.dumps({"type": "user", "timestamp": "igår"}),
             ("assistant", "2026-12-01T09:50:00Z")]
        self.assertEqual(self.active(e), 0)

    def test_single_or_no_entries_is_zero(self):
        self.assertEqual(self.active([]), 0)
        self.assertEqual(self.active([("user", "2026-12-01T09:00:00Z")]), 0)


class FindTranscriptTest(unittest.TestCase):
    def test_find_by_session_id(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "proj-a"))
            os.makedirs(os.path.join(d, "proj-b"))
            want = os.path.join(d, "proj-b", "sess-1.jsonl")
            open(want, "w").close()
            self.assertEqual(timelog.find_transcript("sess-1", d), want)
            self.assertIsNone(timelog.find_transcript("saknas", d))


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.addCleanup(self.tmp.cleanup)

    def test_ledger_accumulates_per_session_and_day(self):
        timelog.record_logged(self.dir, "s1", DAY, 20)
        timelog.record_logged(self.dir, "s1", DAY, 10)
        timelog.record_logged(self.dir, "s1", date(2026, 12, 2), 5)
        timelog.record_logged(self.dir, "s2", DAY, 7)
        self.assertEqual(timelog.logged_minutes(self.dir, "s1", DAY), 30)
        self.assertEqual(timelog.logged_minutes(self.dir, "s1", date(2026, 12, 2)), 5)
        self.assertEqual(timelog.logged_minutes(self.dir, "s2", DAY), 7)
        self.assertEqual(timelog.logged_minutes(self.dir, "s3", DAY), 0)

    def test_corrupt_ledger_is_treated_as_empty(self):
        with open(os.path.join(self.dir, ".sessions.json"), "w") as fh:
            fh.write("{trasig")
        self.assertEqual(timelog.logged_minutes(self.dir, "s1", DAY), 0)
        timelog.record_logged(self.dir, "s1", DAY, 5)
        self.assertEqual(timelog.logged_minutes(self.dir, "s1", DAY), 5)

    def test_suggest_subtracts_logged_and_never_negative(self):
        t = write_transcript(self.dir, [("user", "2026-12-01T09:00:00Z"), ("assistant", "2026-12-01T09:30:00Z")])
        utc = timezone.utc
        self.assertEqual(timelog.suggest_minutes(self.dir, "s1", t, DAY, tz=utc), (30, 30, 0))
        timelog.record_logged(self.dir, "s1", DAY, 20)
        self.assertEqual(timelog.suggest_minutes(self.dir, "s1", t, DAY, tz=utc), (10, 30, 20))
        timelog.record_logged(self.dir, "s1", DAY, 50)
        self.assertEqual(timelog.suggest_minutes(self.dir, "s1", t, DAY, tz=utc), (0, 30, 70))


if __name__ == "__main__":
    unittest.main()
