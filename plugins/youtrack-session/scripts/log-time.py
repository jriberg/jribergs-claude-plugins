#!/usr/bin/env python3
"""Lägger till tid i dagens tidsrapport (format för `youtrack-time import`).

Användning: log-time.py ISSUE DURATION [--date YYYY-MM-DD] [--comment TEXT] [--session-id ID]
            log-time.py --suggest --session-id ID [--date YYYY-MM-DD]
Fil: $YOUTRACK_SESSION_DIR eller ~/youtrack-timereports/YYYY-MM-DD.csv
Samma ärende och dag slås ihop till en rad.
"""
import argparse
import os
import re
import sys
from datetime import date

import timelog


def main():
    p = argparse.ArgumentParser()
    p.add_argument("issue", nargs="?")
    p.add_argument("duration", nargs="?")
    p.add_argument("--date", default=date.today().isoformat())
    p.add_argument("--comment", default="")
    p.add_argument("--session-id")
    p.add_argument("--suggest", action="store_true", help="föreslå tid från sessionens transkript")
    p.add_argument("--transcript", help="transkriptfil (annars slås den upp via --session-id)")
    p.add_argument("--projects-dir", help="katalog med transkript (standard ~/.claude/projects)")
    a = p.parse_args()

    try:
        day = date.fromisoformat(a.date)
    except ValueError:
        sys.exit(f"Ogiltigt datum '{a.date}', använd YYYY-MM-DD.")

    if a.suggest:
        if not a.session_id:
            p.error("--suggest kräver --session-id")
        transcript = a.transcript or timelog.find_transcript(a.session_id, a.projects_dir)
        if not transcript or not os.path.exists(transcript):
            sys.exit("Hittade inget transkript för sessionen.")
        suggestion, active, logged = timelog.suggest_minutes(timelog.report_dir(), a.session_id, transcript, day)
        print(f"FÖRSLAG {suggestion} aktiv={active} loggat={logged}")
        return
    if not a.issue or not a.duration:
        p.error("ISSUE och DURATION krävs (eller --suggest)")

    issue = a.issue.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*-\d+", issue):
        sys.exit(f"Ogiltigt ärende-ID '{a.issue}'.")
    minutes = timelog.parse_duration(a.duration)

    path, total = timelog.add_entry(timelog.report_dir(), day, issue, minutes, a.comment)
    if a.session_id:
        timelog.record_logged(timelog.report_dir(), a.session_id, day, minutes)
    print(f"Loggade {minutes} min på {issue} ({day}), totalt {total} min den dagen, i {path}")


if __name__ == "__main__":
    main()
