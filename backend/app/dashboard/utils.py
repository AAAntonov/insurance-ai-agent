from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def in_date_range(
    value: str | None,
    date_from: str | None,
    date_to: str | None,
) -> bool:
    dt = parse_dt(value)
    if dt is None:
        return True
    start = parse_dt(date_from)
    end = parse_dt(date_to)
    if start and dt < start:
        return False
    if end and dt > end:
        return False
    return True


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    sorted_vals = sorted(values)
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return sorted_vals[f]
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def duration_ms(start: str | None, end: str | None) -> float | None:
    s = parse_dt(start)
    e = parse_dt(end)
    if s and e:
        return max(0.0, (e - s).total_seconds() * 1000)
    return None


def bucket_period(dt: datetime, interval: str) -> str:
    if interval == "week":
        iso = dt.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if interval == "month":
        return dt.strftime("%Y-%m")
    return dt.strftime("%Y-%m-%d")


def top_counts(counter: dict[str, int], limit: int = 10) -> list[dict[str, Any]]:
    return [
        {"id": key, "count": count}
        for key, count in sorted(counter.items(), key=lambda x: (-x[1], x[0]))[:limit]
    ]
