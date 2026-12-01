#!/usr/bin/env python3
"""Hooks som ger sessionen ett läsbart namn.

  title_hook.py start    SessionStart: reservnamn + fråga efter ärende och namn
  title_hook.py prompt   UserPromptSubmit: fångar svaret och sätter sessionsnamnet

Hook-JSON läses från stdin. Skriptet avslutar alltid med 0 så att en trasig hook
aldrig blockerar sessionen.
"""
import json
import os
import re
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
CONTEXT_FILE = os.path.join(HERE, "..", "hooks", "session-context.md")

TICKET = re.compile(r"^\s*([A-Z][A-Z0-9_]*-\d+)\b\s*[:\-–]?\s*(.*)$")
NO_TICKET = re.compile(r"^\s*inget\s+ärende\b\s*[:\-–]?\s*(.*)$", re.I)


def report_dir():
    # Byts mot timelog.report_dir() i nästa steg.
    return os.environ.get("YOUTRACK_SESSION_DIR") or os.path.expanduser("~/youtrack-timereports")


def parse_answer(prompt):
    """Titel ur ett svar på sessionsfrågan, "" för svar utan titel, annars None."""
    lines = prompt.strip().splitlines()
    first = lines[0] if lines else ""
    m = TICKET.match(first)
    if m:
        return f"{m.group(1)} {m.group(2).strip()}".strip()
    m = NO_TICKET.match(first)
    if m:
        return m.group(1).strip()
    return None


def fallback_title(cwd, day):
    return f"{os.path.basename(cwd.rstrip('/')) or cwd} · {day:%Y-%m-%d}"


def _marker(directory, session_id):
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", session_id)
    return os.path.join(directory, ".pending", safe)


def handle_start(payload, context_text, directory, today):
    out = {"hookEventName": "SessionStart", "additionalContext": context_text}
    if not payload.get("session_title"):
        out["sessionTitle"] = fallback_title(payload.get("cwd", ""), today)
    marker = _marker(directory, payload["session_id"])
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    open(marker, "w").close()
    return {"hookSpecificOutput": out}


def handle_prompt(payload, directory):
    marker = _marker(directory, payload["session_id"])
    if not os.path.exists(marker):
        return None
    title = parse_answer(payload.get("prompt", ""))
    if title is None:
        return None
    os.remove(marker)
    if not title:
        return None
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "sessionTitle": title}}


def main(argv):
    try:
        payload = json.load(sys.stdin)
        if argv and argv[0] == "start":
            with open(CONTEXT_FILE, encoding="utf-8") as fh:
                context = fh.read()
            result = handle_start(payload, context, report_dir(), date.today())
        elif argv and argv[0] == "prompt":
            result = handle_prompt(payload, report_dir())
        else:
            result = None
        if result:
            print(json.dumps(result, ensure_ascii=False))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
