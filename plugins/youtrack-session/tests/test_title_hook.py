import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)

import title_hook  # noqa: E402


class ParseAnswerTest(unittest.TestCase):
    def test_parse_answer_table(self):
        cases = [
            ("ABC-123 byt cert", "ABC-123 byt cert"),
            ("ABC-123: byt cert", "ABC-123 byt cert"),
            ("ABC-123 - byt cert", "ABC-123 byt cert"),
            ("inget ärende: byt cert", "byt cert"),
            ("Inget ärende byt cert", "byt cert"),
            ("inget ärende", ""),
            ("abc-123 byt", None),
            ("fixa vagrant-1 felet", None),
            ("hej", None),
        ]
        for prompt, expected in cases:
            with self.subTest(prompt=prompt):
                self.assertEqual(title_hook.parse_answer(prompt), expected)


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.addCleanup(self.tmp.cleanup)

    def marker(self, sid="s1"):
        return os.path.join(self.dir, ".pending", sid)

    def start(self, **extra):
        payload = {"session_id": "s1", "cwd": "/x/proj", **extra}
        return title_hook.handle_start(payload, "KONTEXT", self.dir, date(2026, 12, 1))

    def test_start_sets_fallback_title_and_marker(self):
        out = self.start()["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertEqual(out["sessionTitle"], "proj · 2026-12-01")
        self.assertEqual(out["additionalContext"], "KONTEXT")
        self.assertTrue(os.path.exists(self.marker()))

    def test_start_keeps_existing_title(self):
        out = self.start(session_title="Mitt namn")["hookSpecificOutput"]
        self.assertNotIn("sessionTitle", out)
        self.assertTrue(os.path.exists(self.marker()))

    def test_prompt_with_marker_and_answer_sets_title_and_removes_marker(self):
        self.start()
        out = title_hook.handle_prompt({"session_id": "s1", "prompt": "ABC-123 byt cert"}, self.dir)
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertEqual(out["hookSpecificOutput"]["sessionTitle"], "ABC-123 byt cert")
        self.assertFalse(os.path.exists(self.marker()))

    def test_prompt_without_marker_ignores_ticket_like_prompt(self):
        out = title_hook.handle_prompt({"session_id": "s1", "prompt": "ABC-123 byt cert"}, self.dir)
        self.assertIsNone(out)

    def test_prompt_with_marker_non_answer_keeps_marker(self):
        self.start()
        out = title_hook.handle_prompt({"session_id": "s1", "prompt": "fixa nåt"}, self.dir)
        self.assertIsNone(out)
        self.assertTrue(os.path.exists(self.marker()))

    def test_prompt_inget_arende_alone_removes_marker_without_title(self):
        self.start()
        out = title_hook.handle_prompt({"session_id": "s1", "prompt": "inget ärende"}, self.dir)
        self.assertNotIn("sessionTitle", (out or {}).get("hookSpecificOutput", {}))
        self.assertFalse(os.path.exists(self.marker()))

    def test_marker_expires_after_three_prompts(self):
        self.start()
        for _ in range(3):
            self.assertIsNone(title_hook.handle_prompt({"session_id": "s1", "prompt": "fixa nåt"}, self.dir))
        self.assertFalse(os.path.exists(self.marker()))
        late = title_hook.handle_prompt({"session_id": "s1", "prompt": "DEF-5 är också trasig"}, self.dir)
        self.assertIsNone(late)

    def test_answer_in_third_prompt_still_counts(self):
        self.start()
        for _ in range(2):
            title_hook.handle_prompt({"session_id": "s1", "prompt": "vad menar du?"}, self.dir)
        out = title_hook.handle_prompt({"session_id": "s1", "prompt": "ABC-1 test"}, self.dir)
        self.assertEqual(out["hookSpecificOutput"]["sessionTitle"], "ABC-1 test")

    def test_start_still_returns_context_when_directory_is_unwritable(self):
        blocker = os.path.join(self.dir, "fil")
        open(blocker, "w").close()
        out = title_hook.handle_start({"session_id": "s1", "cwd": "/x/proj"}, "KONTEXT",
                                      os.path.join(blocker, "under"), date(2026, 12, 1))
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], "KONTEXT")


class MainTest(unittest.TestCase):
    def test_main_always_exits_zero_on_garbage_stdin(self):
        for sub in ("start", "prompt"):
            with self.subTest(sub=sub):
                r = subprocess.run(
                    [sys.executable, os.path.join(SCRIPTS, "title_hook.py"), sub],
                    input="inte json", capture_output=True, text=True,
                    env={**os.environ, "YOUTRACK_SESSION_DIR": tempfile.mkdtemp()},
                )
                self.assertEqual(r.returncode, 0)
                self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
