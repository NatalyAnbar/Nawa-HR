from datetime import timedelta


def calculate_working_days(start_date, end_date):
    """
    Calculate the number of working days between two dates,
    excluding Fridays (weekday=4) and Saturdays (weekday=5).
    """
    count = 0
    current_date = start_date
    while current_date <= end_date:
        if current_date.weekday() not in (4, 5):  # 4=Fri, 5=Sat
            count += 1
        current_date += timedelta(days=1)
    return count
