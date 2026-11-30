from datetime import date, datetime

from nyc_taxi.features.calendar import holidays_between, nonexistent_local_hours, us_federal_holidays


def test_2026_holidays():
    h = us_federal_holidays(2026)
    assert h[date(2026, 1, 19)] == "mlk_day"
    assert h[date(2026, 2, 16)] == "presidents_day"
    assert h[date(2026, 5, 25)] == "memorial_day"
    assert h[date(2026, 9, 7)] == "labor_day"
    assert h[date(2026, 11, 26)] == "thanksgiving"


def test_holidays_between_first_quarter():
    assert holidays_between(date(2026, 1, 1), date(2026, 3, 31)) == [
        date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16)
    ]


def test_spring_forward_hour_2026():
    gap = nonexistent_local_hours(datetime(2026, 1, 1), datetime(2026, 6, 30, 23), "America/New_York")
    assert gap == [datetime(2026, 3, 8, 2)]
