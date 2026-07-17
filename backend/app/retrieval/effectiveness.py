from datetime import date, datetime


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date() if "T" in value else date.fromisoformat(value)


def is_effective(
    *,
    status: str,
    effective_from: str | None,
    effective_to: str | None,
    as_of: date | None = None,
) -> bool:
    if status != "active":
        return False
    today = as_of or date.today()
    start = parse_date(effective_from)
    end = parse_date(effective_to)
    if start and today < start:
        return False
    if end and today > end:
        return False
    return True
