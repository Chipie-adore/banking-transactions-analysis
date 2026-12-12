from __future__ import annotations

import json
from typing import Any

import pandas as pd

from .utils import get_logger, load_transactions, load_user_settings, parse_date, successful_transactions
from .views import get_currency_rates, get_stock_prices

logger = get_logger(__name__)


def filter_period(df: pd.DataFrame, date_time_str: str, period: str = "M") -> pd.DataFrame:
    """Фильтрует операции за W, M, Y или ALL до переданной даты включительно."""
    end = parse_date(date_time_str)
    period = period.upper()
    if period == "W":
        start = (end - pd.Timedelta(days=end.dayofweek)).normalize()
    elif period == "M":
        start = end.replace(day=1).normalize()
    elif period == "Y":
        start = end.replace(month=1, day=1).normalize()
    elif period == "ALL":
        start = pd.Timestamp.min
    else:
        raise ValueError("Период должен быть W, M, Y или ALL")

    work = df.copy()
    work["Дата операции"] = pd.to_datetime(work["Дата операции"], errors="coerce")
    work["Сумма платежа"] = pd.to_numeric(work["Сумма платежа"], errors="coerce").fillna(0)
    return work[work["Дата операции"].between(start, end, inclusive="both")].copy()


def _group_amount(df: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """Группирует суммы без промежуточного округления, затем округляет итог."""
    grouped = (
        df.loc[mask]
        .assign(amount=lambda frame: frame["Сумма платежа"].abs())
        .groupby("Категория", as_index=False)["amount"].sum()
        .sort_values("amount", ascending=False, kind="stable")
    )
    return grouped


def get_expenses(df: pd.DataFrame) -> dict[str, Any]:
    expense_rows = df.loc[df["Сумма платежа"] < 0]
    total = int(round(float(expense_rows["Сумма платежа"].abs().sum())))
    special_mask = expense_rows["Категория"].isin(["Переводы", "Наличные"])
    special = _group_amount(expense_rows, special_mask)
    ordinary = _group_amount(expense_rows, ~special_mask)

    main_records = [
        {"category": row["Категория"], "amount": int(round(float(row["amount"])))}
        for row in ordinary.head(7).to_dict(orient="records")
    ]
    if len(ordinary) > 7:
        rest_amount = int(round(float(ordinary.iloc[7:]["amount"].sum())))
        main_records.append({"category": "Остальное", "amount": rest_amount})

    transfers_and_cash = [
        {"category": row["Категория"], "amount": int(round(float(row["amount"])))}
        for row in special.to_dict(orient="records")
    ]
    return {"total_amount": total, "main": main_records, "transfers_and_cash": transfers_and_cash}


def get_income(df: pd.DataFrame) -> dict[str, Any]:
    income_mask = df["Сумма платежа"] > 0
    grouped = _group_amount(df, income_mask)
    return {
        "total_amount": int(round(float(df.loc[income_mask, "Сумма платежа"].sum()))),
        "main": [
            {"category": row["Категория"], "amount": int(round(float(row["amount"]))) }
            for row in grouped.to_dict(orient="records")
        ],
    }


def events_page(date_time_str: str, period: str = "M") -> str:
    """Формирует JSON страницы событий за выбранный период."""
    try:
        df = successful_transactions(load_transactions())
        filtered = filter_period(df, date_time_str, period)
        settings = load_user_settings()
        result = {
            "expenses": get_expenses(filtered),
            "income": get_income(filtered),
            "currency_rates": get_currency_rates(settings["user_currencies"]),
            "stock_prices": get_stock_prices(settings["user_stocks"]),
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    except (ValueError, FileNotFoundError) as error:
        logger.exception("Не удалось сформировать страницу событий")
        return json.dumps({"error": str(error)}, ensure_ascii=False)


main_events = events_page
