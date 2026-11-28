from datetime import date, timedelta


def calculate_leave_days(start_date, end_date):
    """Count inclusive weekdays except Sundays."""
    if isinstance(start_date, str):
        start_date = date.fromisoformat(start_date)
    if isinstance(end_date, str):
        end_date = date.fromisoformat(end_date)

    if end_date < start_date:
        return 0

    total = 0
    current = start_date
    while current <= end_date:
        if current.weekday() != 6:
            total += 1
        current += timedelta(days=1)
    return total
