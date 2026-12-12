import json

from src.utils import load_transactions, load_user_settings, parse_datetime_series


def test_load_transactions():
    df = load_transactions()
    assert not df.empty
    assert "Дата операции" in df.columns
    assert str(df["Дата операции"].dtype).startswith("datetime64")


def test_load_user_settings():
    settings = load_user_settings()
    assert settings["user_currencies"]
    assert settings["user_stocks"]


def test_parse_iso_and_russian_dates_consistently():
    parsed = parse_datetime_series(__import__("pandas").Series(["2021-12-01", "31.12.2021 12:30:00"]))
    assert parsed.iloc[0].strftime("%Y-%m-%d") == "2021-12-01"
    assert parsed.iloc[1].strftime("%Y-%m-%d %H:%M:%S") == "2021-12-31 12:30:00"
