#!/usr/bin/env python3
"""Lägger till tid i dagens tidsrapport (format för `youtrack-time import`).

Användning: log-time.py ISSUE DURATION [--date YYYY-MM-DD] [--comment TEXT]
Fil: $YOUTRACK_SESSION_DIR eller ~/youtrack-timereports/YYYY-MM-DD.csv
Samma ärende och dag slås ihop till en rad.
"""
import argparse
import re
import sys
from datetime import date

import timelog


def main():
    p = argparse.ArgumentParser()
    p.add_argument("issue")
    p.add_argument("duration")
    p.add_argument("--date", default=date.today().isoformat())
    p.add_argument("--comment", default="")
    a = p.parse_args()

    issue = a.issue.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*-\d+", issue):
        sys.exit(f"Ogiltigt ärende-ID '{a.issue}'.")
    try:
        day = date.fromisoformat(a.date)
    except ValueError:
        sys.exit(f"Ogiltigt datum '{a.date}', använd YYYY-MM-DD.")
    minutes = timelog.parse_duration(a.duration)

    path, total = timelog.add_entry(timelog.report_dir(), day, issue, minutes, a.comment)
    print(f"Loggade {minutes} min på {issue} ({day}), totalt {total} min den dagen, i {path}")


if __name__ == "__main__":
    main()
