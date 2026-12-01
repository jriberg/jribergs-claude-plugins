"""Gemensam logik för youtrack-session: tidsformat och dagliga CSV-filer."""
import csv
import fcntl
import io
import os
import re
import sys
import tempfile
from datetime import date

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
                rows = [r for r in csv.reader(fh, delimiter=";") if r][1:]
        for row in rows:
            if row[1] == issue:
                minutes += int(row[2])
                parts = [c for c in row[4].split("; ") if c]
                if comment and comment not in parts:
                    parts.append(comment)
                row[2], row[3], row[4] = str(minutes), _hours(minutes), "; ".join(parts)
                break
        else:
            rows.append([day.isoformat(), issue, str(minutes), _hours(minutes), comment])
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(rows)
        locked_write(directory, path, buf.getvalue())
    return path, minutes
