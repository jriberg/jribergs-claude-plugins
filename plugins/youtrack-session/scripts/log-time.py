#!/usr/bin/env python3
"""Lägger till en rad i månadens tidslogg-CSV (format för `youtrack-time import`).

Användning: log-time.py ISSUE DURATION [--date YYYY-MM-DD] [--comment TEXT]
Fil: $YOUTRACK_SESSION_DIR eller ~/.local/share/youtrack-session/YYYY-MM.csv
"""
import argparse
import csv
import os
import re
import sys
from datetime import date

HEADER = ["date", "issue", "minutes", "hours", "comment"]
DURATION = re.compile(r"^(?:(?P<h>\d+(?:[.,]\d+)?)h)?\s*(?:(?P<m>\d+)m?)?$", re.I)


def parse_duration(text):
    text = text.strip()
    if re.fullmatch(r"\d+", text):
        minutes = int(text)
    else:
        m = DURATION.match(text)
        if not m or (m["h"] is None and m["m"] is None):
            sys.exit(f"Ogiltigt tidsformat '{text}'. Exempel: 2h30m, 45m, 1.5h, 90")
        minutes = round(float(m["h"].replace(",", ".")) * 60) if m["h"] else 0
        minutes += int(m["m"]) if m["m"] else 0
    if minutes <= 0:
        sys.exit("Tiden måste vara större än noll.")
    return minutes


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
    minutes = parse_duration(a.duration)

    base = os.environ.get("YOUTRACK_SESSION_DIR") or os.path.expanduser("~/.local/share/youtrack-session")
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, f"{day:%Y-%m}.csv")
    new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";", lineterminator="\n")
        if new:
            w.writerow(HEADER)
        w.writerow([day.isoformat(), issue, minutes, f"{minutes / 60:.2f}".replace(".", ","),
                    " ".join(a.comment.split())])
    print(f"Loggade {minutes} min på {issue} ({day}) i {path}")


main()
