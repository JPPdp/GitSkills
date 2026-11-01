#!/usr/bin/env python3
"""Compute ClickUp millisecond bounds for a footage-pull window, in Mountain time.

ClickUp stores comment timestamps in milliseconds since the Unix epoch (UTC).
When filtering comments to a date range, you need the start and end of the
range expressed in that format. Days run midnight to midnight America/Denver,
because crews log in Mountain time: a UTC day would credit anything posted after
6 pm MDT (5 pm MST) to the next day. This script does that math.

Usage:
    python footage_window.py YYYY-MM-DD                   # single day
    python footage_window.py YYYY-MM-DD YYYY-MM-DD        # inclusive range (start, end)
    python footage_window.py today                        # today (Mountain date)
    python footage_window.py yesterday today              # rolling 2-day window
    python footage_window.py week-of YYYY-MM-DD           # Mon-Sun week containing that date
    python footage_window.py --from-ms 1791384004302 ...  # reverse: ms timestamps -> Mountain time

Output is a single JSON line so it's easy to parse from bash:
    {"start_ms": 1779084000000, "end_ms": 1779256799999, "start_iso": "...", "end_iso": "...",
     "days": 2, "tz": "America/Denver"}

--from-ms prints one line per value, e.g. `1791384004302  Wed 2026-10-07 08:40 MDT`, for the
epoch-millisecond strings ClickUp puts in date_created / date_updated / date_closed / due_date.
Mountain time comes from zoneinfo; if the platform has no tz database (Windows without the
`tzdata` package) both modes warn on stderr and fall back to UTC, and say so ("tz": "UTC").

For ad-hoc pulls, pipe the start_ms / end_ms into comment filtering directly:
    BOUNDS=$(python footage_window.py 2026-05-18 2026-05-19)
    START_MS=$(echo $BOUNDS | python -c "import json,sys; print(json.load(sys.stdin)['start_ms'])")
"""

import datetime as dt
import json
import sys

ZONE = "America/Denver"


def mountain() -> dt.tzinfo:
    """America/Denver, or UTC with a stderr warning where there is no tz database."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(ZONE)
    except Exception:  # no tz database on this platform
        print(f"warning: {ZONE} unavailable (install tzdata); using UTC days instead",
              file=sys.stderr)
        return dt.timezone.utc


def tz_name(tz: dt.tzinfo) -> str:
    return "UTC" if tz is dt.timezone.utc else ZONE


def parse_day(token: str, tz: dt.tzinfo) -> dt.date:
    if token == "today":
        return dt.datetime.now(tz).date()
    if token == "yesterday":
        return dt.datetime.now(tz).date() - dt.timedelta(days=1)
    return dt.date.fromisoformat(token)


def bounds(start: dt.date, end: dt.date, tz: dt.tzinfo) -> dict:
    if end < start:
        start, end = end, start
    start_dt = dt.datetime(start.year, start.month, start.day, 0, 0, 0, tzinfo=tz)
    end_dt = dt.datetime(end.year, end.month, end.day, 23, 59, 59, tzinfo=tz)
    return {
        "start_ms": int(start_dt.timestamp() * 1000),
        "end_ms": int(end_dt.timestamp() * 1000) + 999,
        "start_iso": start_dt.isoformat(),
        "end_iso": end_dt.isoformat(),
        "days": (end - start).days + 1,
        "tz": tz_name(tz),
    }


def week_of(token: str, tz: dt.tzinfo) -> dict:
    """Monday 00:00 through Sunday 23:59:59 Mountain time, for the week containing the date."""
    d = parse_day(token, tz)
    monday = d - dt.timedelta(days=d.weekday())
    sunday = monday + dt.timedelta(days=6)
    return bounds(monday, sunday, tz)


def from_ms(tokens: list[str]) -> int:
    """Print each epoch-millisecond timestamp as Mountain time."""
    tz = mountain()
    for tok in tokens:
        ms = int(tok)
        local = dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).astimezone(tz)
        print(f"{ms}  {local.strftime('%a %Y-%m-%d %H:%M %Z')}")
    return 0


def main(argv):
    args = argv[1:]
    if not args:
        print(__doc__, file=sys.stderr)
        return 1

    if args[0] == "--from-ms":
        if len(args) < 2:
            print(__doc__, file=sys.stderr)
            return 1
        try:
            return from_ms(args[1:])
        except ValueError as exc:
            print(f"error: --from-ms takes integer milliseconds ({exc})", file=sys.stderr)
            return 1
    if args[0] == "week-of" and len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 1
    tz = mountain()
    try:
        if args[0] == "week-of":
            result = week_of(args[1], tz)
        elif len(args) == 1:
            d = parse_day(args[0], tz)
            result = bounds(d, d, tz)
        elif len(args) == 2:
            result = bounds(parse_day(args[0], tz), parse_day(args[1], tz), tz)
        else:
            print(__doc__, file=sys.stderr)
            return 1
    except ValueError as exc:
        print(f"error: dates are YYYY-MM-DD, today or yesterday ({exc})", file=sys.stderr)
        return 1

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
