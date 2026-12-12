import pandas as pd

from src.events import filter_period, get_expenses, get_income


def transactions():
    dates = [
        "2021-11-29", "2021-12-01", "2021-12-04", "2021-12-06",
        "2021-12-07", "2021-12-08", "2021-12-09", "2021-12-10",
        "2021-12-11", "2021-12-12", "2021-12-13", "2021-12-14",
    ]
    categories = ["Еда", "Еда", "Транспорт", "Связь", "Аптеки", "Дом", "Одежда", "Кафе", "Спорт", "Переводы", "Наличные", "Зарплата"]
    amounts = [-100, -200, -300, -400, -500, -600, -700, -800, -900, -1000, -1100, 5000]
    return pd.DataFrame({"Дата операции": dates, "Категория": categories, "Сумма платежа": amounts})


def test_period_filters_week_month_year_and_all():
    df = transactions()
    assert len(filter_period(df, "2021-12-14 23:59:59", "W")) == 2
    assert len(filter_period(df, "2021-12-14 23:59:59", "M")) == 11
    assert len(filter_period(df, "2021-12-14 23:59:59", "Y")) == 12
    assert len(filter_period(df, "2021-12-14 23:59:59", "ALL")) == 12


def test_expenses_top_seven_rest_and_special_categories():
    df = transactions().iloc[:11].copy()
    result = get_expenses(df)
    assert len(result["main"]) == 8
    assert result["main"][-1]["category"] == "Остальное"
    assert [x["category"] for x in result["transfers_and_cash"]] == ["Наличные", "Переводы"]
    assert result["total_amount"] == 6600


def test_income_categories_and_integer_totals():
    result = get_income(transactions())
    assert result["total_amount"] == 5000
    assert result["main"] == [{"category": "Зарплата", "amount": 5000}]


def test_events_json_page_contains_all_required_sections(monkeypatch):
    import json
    import src.events as events

    df = transactions()
    monkeypatch.setattr(events, "load_transactions", lambda: df.assign(Статус="OK"))
    monkeypatch.setattr(events, "load_user_settings", lambda: {"user_currencies": ["USD"], "user_stocks": ["AAPL"]})
    monkeypatch.setattr(events, "get_currency_rates", lambda values: [{"currency": "USD", "rate": 90.0}])
    monkeypatch.setattr(events, "get_stock_prices", lambda values: [{"stock": "AAPL", "price": 150.0}])

    result = json.loads(events.events_page("2021-12-14 23:59:59", "M"))
    assert set(result) == {"expenses", "income", "currency_rates", "stock_prices"}
    assert set(result["expenses"]) == {"total_amount", "main", "transfers_and_cash"}
    assert set(result["income"]) == {"total_amount", "main"}
