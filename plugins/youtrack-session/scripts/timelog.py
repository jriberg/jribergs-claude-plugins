"""Gemensam logik för youtrack-session: tidsformat och dagliga CSV-filer."""
import csv
import fcntl
import glob
import io
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, time, timedelta

HEADER = ["date", "issue", "minutes", "hours", "comment"]
DURATION = re.compile(r"^(?:(?P<h>\d+(?:[.,]\d+)?)h)?\s*(?:(?P<m>\d+)m?)?$", re.I)


def report_dir():
    """Katalog för tidsrapporter: $YOUTRACK_SESSION_DIR eller ~/youtrack-timereports."""
    return os.path.expanduser(os.environ.get("YOUTRACK_SESSION_DIR") or "~/youtrack-timereports")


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


def _hours(minutes):
    return f"{minutes / 60:.2f}".replace(".", ",")


def locked_write(directory, path, text):
    """Skriver `text` atomiskt till `path` (anroparen håller låset)."""
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


class _Lock:
    def __init__(self, directory):
        os.makedirs(directory, exist_ok=True)
        self._fh = open(os.path.join(directory, ".lock"), "w")

    def __enter__(self):
        fcntl.flock(self._fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        self._fh.close()


def lock(directory):
    return _Lock(directory)


def add_entry(directory, day, issue, minutes, comment):
    """Lägger till (eller slår ihop) en post i dagens fil. Returnerar (sökväg, ärendets minuter)."""
    comment = " ".join(comment.split())
    path = os.path.join(directory, f"{day:%Y-%m-%d}.csv")
    with lock(directory):
        rows = []
        if os.path.exists(path):
            with open(path, encoding="utf-8", newline="") as fh:
                rows = [r for r in csv.reader(fh, delimiter=";") if r]
            if rows and rows[0] == HEADER:
                rows = rows[1:]
        for row in rows:
            # Rader som inte följer formatet (handredigerade) lämnas orörda.
            if len(row) == 5 and row[2].isdigit() and row[1].upper() == issue:
                minutes += int(row[2])
                parts = [c for c in row[4].split("; ") if c]
                if comment and comment not in parts:
                    parts.append(comment)
                row[1], row[2], row[3], row[4] = issue, str(minutes), _hours(minutes), "; ".join(parts)
                break
        else:
            rows.append([day.isoformat(), issue, str(minutes), _hours(minutes), comment])
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(rows)
        locked_write(directory, path, buf.getvalue())
    return path, minutes


LEDGER = ".sessions.json"
ACTIVITY_TYPES = ("user", "assistant")


def _day_bounds(day, tz):
    start = datetime.combine(day, time.min, tzinfo=tz) if tz else datetime.combine(day, time.min).astimezone()
    nxt = day + timedelta(days=1)
    end = datetime.combine(nxt, time.min, tzinfo=tz) if tz else datetime.combine(nxt, time.min).astimezone()
    return start, end


def active_minutes(transcript_path, day, gap_minutes=45, tz=None):
    """Aktiv tid (hela minuter) under `day` i `tz` (None = lokal tidszon).

    Tid mellan efterföljande user/assistant-poster räknas om luckan är högst
    `gap_minutes`; trasiga rader och poster utan giltig tidsstämpel hoppas över.
    """
    stamps = []
    with open(transcript_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                entry = json.loads(line)
                if entry.get("type") not in ACTIVITY_TYPES:
                    continue
                stamps.append(datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")))
            except (ValueError, KeyError, AttributeError, TypeError):
                continue
    stamps = [s for s in stamps if s.tzinfo]
    stamps.sort()
    start, end = _day_bounds(day, tz)
    seconds = 0.0
    for a, b in zip(stamps, stamps[1:]):
        if b - a > timedelta(minutes=gap_minutes):
            continue
        lo, hi = max(a, start), min(b, end)
        if hi > lo:
            seconds += (hi - lo).total_seconds()
    return round(seconds / 60)


def find_transcript(session_id, projects_dir=None):
    base = projects_dir or os.path.expanduser("~/.claude/projects")
    hits = glob.glob(os.path.join(glob.escape(base), "*", glob.escape(session_id) + ".jsonl"))
    return hits[0] if hits else None


def _read_ledger(directory):
    try:
        with open(os.path.join(directory, LEDGER), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def logged_minutes(directory, session_id, day):
    try:
        return int(_read_ledger(directory).get(session_id, {}).get(day.isoformat(), 0))
    except (AttributeError, TypeError, ValueError):
        return 0


def record_logged(directory, session_id, day, minutes):
    with lock(directory):
        data = _read_ledger(directory)
        per_day = data.setdefault(session_id, {})
        per_day[day.isoformat()] = logged_minutes(directory, session_id, day) + minutes
        locked_write(directory, os.path.join(directory, LEDGER), json.dumps(data, indent=1))


def suggest_minutes(directory, session_id, transcript_path, day, tz=None):
    """(förslag, aktiv, redan_loggat); förslaget är aldrig negativt."""
    active = active_minutes(transcript_path, day, tz=tz)
    logged = logged_minutes(directory, session_id, day)
    return max(0, active - logged), active, logged
