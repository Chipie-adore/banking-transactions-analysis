import json

import pandas as pd

from src.views import get_greeting, get_top_transactions, get_card_data, filter_by_date


def test_greeting_boundaries():
    assert get_greeting(5) == "Доброй ночи"
    assert get_greeting(6) == "Доброе утро"
    assert get_greeting(11) == "Доброе утро"
    assert get_greeting(12) == "Добрый день"
    assert get_greeting(17) == "Добрый день"
    assert get_greeting(18) == "Добрый вечер"
    assert get_greeting(22) == "Добрый вечер"
    assert get_greeting(23) == "Доброй ночи"


def test_top_transactions_sorted_by_original_payment_amount():
    df = pd.DataFrame({
        "Статус": ["OK"] * 6,
        "Дата операции": pd.to_datetime(["2021-01-01"] * 6),
        "Сумма платежа": [-10, -50, 20, -40, 30, -100],
        "Категория": ["А"] * 6,
        "Описание": ["Тест"] * 6,
    })
    result = get_top_transactions(df)
    assert len(result) == 5
    assert [x["amount"] for x in result] == [30, 20, -10, -40, -50]
    assert set(result[0]) == {"date", "amount", "category", "description"}
    assert result[0]["date"] == "01.01.2021"


def test_card_cashback_is_one_percent_of_expenses():
    df = pd.DataFrame({
        "Статус": ["OK", "OK", "FAILED"],
        "Номер карты": ["*1234", "*1234", "*5678"],
        "Сумма платежа": [-1000, -250, -900],
    })
    assert get_card_data(df) == [{"last_digits": "1234", "total_spent": 1250.0, "cashback": 12.5}]


def test_filter_by_date_is_month_to_datetime_inclusive():
    df = pd.DataFrame({"Дата операции": pd.to_datetime([
        "2021-11-30 23:59:59", "2021-12-01 00:00:00", "2021-12-15 12:00:00",
        "2021-12-16 00:00:00",
    ])})
    result = filter_by_date(df, "2021-12-15 12:00:00")
    assert len(result) == 2


def test_main_page_builds_required_json(monkeypatch):
    import src.views as views

    df = pd.DataFrame({
        "Статус": ["OK"] * 6,
        "Дата операции": pd.to_datetime(["2021-12-01"] * 6),
        "Номер карты": ["*1234"] * 6,
        "Сумма платежа": [-100, -200, 300, -400, 500, -600],
        "Категория": ["Еда"] * 6,
        "Описание": [f"Операция {i}" for i in range(6)],
    })
    monkeypatch.setattr(views, "load_transactions", lambda: df)
    monkeypatch.setattr(views, "load_user_settings", lambda: {
        "user_currencies": ["USD"], "user_stocks": ["AAPL"]
    })
    monkeypatch.setattr(views, "get_currency_rates", lambda values: [{"currency": "USD", "rate": 90.0}])
    monkeypatch.setattr(views, "get_stock_prices", lambda values: [{"stock": "AAPL", "price": 150.0}])

    result = json.loads(views.main_page("2021-12-31 23:59:59"))
    assert result["greeting"] == "Доброй ночи"
    assert len(result["cards"]) == 1
    assert len(result["top_transactions"]) == 5
    assert [row["amount"] for row in result["top_transactions"]] == [500, 300, -100, -200, -400]
    assert result["currency_rates"][0]["rate"] > 0
    assert result["stock_prices"][0]["price"] > 0


def test_api_failures_return_positive_fallback_values(monkeypatch):
    import requests
    import src.views as views

    def fail_request(*args, **kwargs):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(views.requests, "get", fail_request)
    currencies = views.get_currency_rates(["USD", "XYZ"])
    stocks = views.get_stock_prices(["AAPL", "UNKNOWN"])
    assert [item["currency"] for item in currencies] == ["USD", "XYZ"]
    assert all(isinstance(item["rate"], float) and item["rate"] > 0 for item in currencies)
    assert [item["stock"] for item in stocks] == ["AAPL", "UNKNOWN"]
    assert all(isinstance(item["price"], float) and item["price"] > 0 for item in stocks)
