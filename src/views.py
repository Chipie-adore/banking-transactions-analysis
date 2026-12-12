from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import pandas as pd
import requests

from .utils import (
    get_logger, load_transactions, load_user_settings, successful_transactions,
)

logger = get_logger(__name__)

# Резервные положительные значения нужны только для сохранения структуры ответа,
# если внешний сервис временно недоступен. Они не являются актуальными котировками.
FALLBACK_CURRENCY_RATES = {"USD": 90.0, "EUR": 98.0}
FALLBACK_STOCK_PRICES = {
    "AAPL": 150.12, "AMZN": 175.00, "GOOGL": 165.00,
    "MSFT": 420.00, "TSLA": 250.00,
}


def get_greeting(hour: int) -> str:
    if not 0 <= hour <= 23:
        raise ValueError("Час должен быть числом от 0 до 23")
    if 6 <= hour < 12:
        return "Доброе утро"
    if 12 <= hour < 18:
        return "Добрый день"
    if 18 <= hour < 23:
        return "Добрый вечер"
    return "Доброй ночи"


def filter_by_date(df: pd.DataFrame, date_time_str: str) -> pd.DataFrame:
    """Оставляет операции с начала месяца по входящую дату и время включительно."""
    end_date = pd.to_datetime(date_time_str, format="%Y-%m-%d %H:%M:%S", errors="raise")
    start_date = end_date.replace(day=1, hour=0, minute=0, second=0)
    work = df.copy()
    work["Дата операции"] = pd.to_datetime(work["Дата операции"], errors="coerce")
    return work[work["Дата операции"].between(start_date, end_date, inclusive="both")].copy()


def get_card_data(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Считает расходы и кешбэк отдельно по каждой карте."""
    cards: list[dict[str, Any]] = []
    work = successful_transactions(df)
    work = work[work["Номер карты"].astype(str).str.strip().ne("")]
    for card_number, group in work.groupby("Номер карты"):
        spent = group.loc[group["Сумма платежа"] < 0, "Сумма платежа"].abs().sum()
        cards.append({
            "last_digits": str(card_number).strip()[-4:],
            "total_spent": round(float(spent), 2),
            "cashback": round(float(spent) / 100, 2),
        })
    return cards


def get_top_transactions(df: pd.DataFrame, top_n: int = 5) -> list[dict[str, Any]]:
    """Возвращает до пяти операций по убыванию исходной суммы платежа."""
    work = successful_transactions(df).copy()
    work["Сумма платежа"] = pd.to_numeric(work["Сумма платежа"], errors="coerce")
    work = work.dropna(subset=["Сумма платежа", "Дата операции"])
    top = work.nlargest(top_n, "Сумма платежа", keep="first")
    result = []
    for _, row in top.iterrows():
        result.append({
            "date": pd.Timestamp(row["Дата операции"]).strftime("%d.%m.%Y"),
            "amount": float(row["Сумма платежа"]),
            "category": str(row["Категория"]),
            "description": str(row["Описание"]),
        })
    return result


def get_currency_rates(currencies: list[str]) -> list[dict[str, Any]]:
    rates = []
    for currency in currencies:
        rate: float | None = None
        try:
            response = requests.get(
                f"https://open.er-api.com/v6/latest/{currency}", timeout=10
            )
            response.raise_for_status()
            payload = response.json()
            value = payload.get("rates", {}).get("RUB")
            if value is not None and float(value) > 0:
                rate = float(value)
        except (requests.RequestException, ValueError, TypeError, AttributeError) as error:
            logger.warning("Ошибка получения курса %s: %s", currency, error)
        if rate is None:
            rate = FALLBACK_CURRENCY_RATES.get(currency, 1.0)
            logger.warning("Для %s использовано резервное значение курса: %s", currency, rate)
        rates.append({"currency": currency, "rate": float(round(rate, 4))})
    return rates


def get_stock_prices(stocks: list[str]) -> list[dict[str, Any]]:
    prices = []
    for stock in stocks:
        price: float | None = None
        try:
            response = requests.get(
                f"https://query1.finance.yahoo.com/v8/finance/chart/{stock}",
                params={"range": "1d", "interval": "1d"},
                headers={"User-Agent": "Mozilla/5.0"}, timeout=10,
            )
            response.raise_for_status()
            payload = response.json()
            results = payload["chart"]["result"]
            if results:
                value = results[0]["meta"].get("regularMarketPrice")
                if value is not None and float(value) > 0:
                    price = float(value)
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
            logger.warning("Ошибка получения цены %s: %s", stock, error)
        if price is None:
            price = FALLBACK_STOCK_PRICES.get(stock, 1.0)
            logger.warning("Для %s использовано резервное значение цены: %s", stock, price)
        prices.append({"stock": stock, "price": float(round(price, 2))})
    return prices


def main_page(date_time_str: str) -> str:
    """Формирует JSON главной страницы на основе данных с начала месяца."""
    try:
        current_date = datetime.strptime(date_time_str, "%Y-%m-%d %H:%M:%S")
        transactions = successful_transactions(load_transactions())
        filtered = filter_by_date(transactions, date_time_str)
        settings = load_user_settings()
        result = {
            "greeting": get_greeting(current_date.hour),
            "cards": get_card_data(filtered),
            "top_transactions": get_top_transactions(filtered, 5),
            "currency_rates": get_currency_rates(settings["user_currencies"]),
            "stock_prices": get_stock_prices(settings["user_stocks"]),
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    except (ValueError, FileNotFoundError) as error:
        logger.exception("Не удалось сформировать главную страницу")
        return json.dumps({"error": str(error)}, ensure_ascii=False)
