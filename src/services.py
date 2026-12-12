from __future__ import annotations

import json
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

import pandas as pd

from .utils import get_logger, parse_datetime_series

logger = get_logger(__name__)

# Российский мобильный номер: +7/7/8, затем код 9XX и семь цифр.
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+7|7|8)[\s().-]*9\d{2}[\s().-]*\d{3}[\s.-]*\d{2}[\s.-]*\d{2}(?!\d)"
)
PERSON_NAME_PATTERN = re.compile(
    r"(?<![А-ЯЁа-яё])[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+[А-ЯЁ]\.(?![А-ЯЁа-яё])"
)


def _as_dataframe(data: pd.DataFrame | list[dict[str, Any]]) -> pd.DataFrame:
    return data.copy() if isinstance(data, pd.DataFrame) else pd.DataFrame(data)


def profitable_cashback_categories(
    data: pd.DataFrame | list[dict[str, Any]], year: int, month: int
) -> str:
    """Оценивает потенциальный кешбэк 1% по расходам каждой категории за месяц."""
    if not 1 <= int(month) <= 12:
        raise ValueError("month должен быть числом от 1 до 12")
    df = _as_dataframe(data)
    if df.empty:
        return json.dumps({}, ensure_ascii=False)
    if "Дата операции" not in df or "Категория" not in df:
        raise ValueError("Для расчета нужны столбцы 'Дата операции' и 'Категория'")

    amount_column = "Сумма платежа" if "Сумма платежа" in df else "Сумма операции"
    if amount_column not in df:
        raise ValueError("Не найден столбец с суммой операции или платежа")

    df["Дата операции"] = parse_datetime_series(df["Дата операции"])
    df[amount_column] = pd.to_numeric(df[amount_column], errors="coerce").fillna(0)
    if "Статус" in df.columns:
        df = df[df["Статус"].astype(str).str.upper().eq("OK")]

    selected = df[
        (df["Дата операции"].dt.year == int(year))
        & (df["Дата операции"].dt.month == int(month))
        & (df[amount_column] < 0)
        & (~df["Категория"].fillna("").isin(["Переводы", "Наличные"]))
    ].copy()
    result = (
        selected.assign(cashback=selected[amount_column].abs() / 100)
        .groupby("Категория")["cashback"].sum()
        .sort_values(ascending=False)
        .round(2)
        .to_dict()
    )
    logger.info("Рассчитан потенциальный кешбэк за %04d-%02d по %d категориям", year, month, len(result))
    return json.dumps(result, ensure_ascii=False, indent=2)


def investment_bank(month: str, transactions: list[dict[str, Any]], limit: int) -> float:
    """Считает сумму округления расходов до ближайшего следующего шага."""
    if type(limit) is not int or limit not in (10, 50, 100):
        raise ValueError("limit должен быть целым числом 10, 50 или 100")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("month должен иметь формат YYYY-MM")
    datetime.strptime(month, "%Y-%m")
    total = Decimal("0")
    step = Decimal(str(limit))
    for transaction in transactions:
        date_value = datetime.strptime(transaction["Дата операции"], "%Y-%m-%d")
        amount = Decimal(str(transaction["Сумма операции"]))
        if date_value.strftime("%Y-%m") == month and amount < 0:
            expense = abs(amount)
            remainder = (step - expense % step) % step
            total += remainder
    result = float(total.quantize(Decimal("0.01")))
    logger.info("Рассчитана инвесткопилка за %s с шагом %s: %s", month, limit, result)
    return result


def simple_search(data: pd.DataFrame | list[dict[str, Any]], query: str) -> str:
    """Ищет подстроку без учета регистра в категории или описании."""
    df = _as_dataframe(data)
    if df.empty or not query:
        return json.dumps([], ensure_ascii=False)
    description = df.get("Описание", pd.Series("", index=df.index)).fillna("").astype(str)
    category = df.get("Категория", pd.Series("", index=df.index)).fillna("").astype(str)
    mask = description.str.contains(query, case=False, regex=False) | category.str.contains(
        query, case=False, regex=False
    )
    result = df.loc[mask].to_json(orient="records", force_ascii=False, date_format="iso")
    logger.info("Поиск по запросу %r: найдено %d операций", query, int(mask.sum()))
    return result


def search_phone_numbers(data: pd.DataFrame | list[dict[str, Any]]) -> str:
    """Возвращает операции, в описании которых есть российский мобильный номер."""
    df = _as_dataframe(data)
    if df.empty or "Описание" not in df:
        return json.dumps([], ensure_ascii=False)
    mask = df["Описание"].fillna("").astype(str).apply(
        lambda value: bool(PHONE_PATTERN.search(value))
    )
    result = df.loc[mask].to_json(orient="records", force_ascii=False, date_format="iso")
    logger.info("Поиск телефонных номеров: найдено %d операций", int(mask.sum()))
    return result


def search_person_transfers(data: pd.DataFrame | list[dict[str, Any]]) -> str:
    """Находит переводы физлицам: категория «Переводы» и имя с инициалом фамилии."""
    df = _as_dataframe(data)
    if df.empty or not {"Категория", "Описание"}.issubset(df.columns):
        return json.dumps([], ensure_ascii=False)
    category_mask = df["Категория"].fillna("").astype(str).str.casefold().eq("переводы")
    description_mask = df["Описание"].fillna("").astype(str).apply(
        lambda value: bool(PERSON_NAME_PATTERN.search(value))
    )
    mask = category_mask & description_mask
    logger.info("Поиск переводов физлицам: найдено %d операций", int(mask.sum()))
    return df.loc[mask].to_json(orient="records", force_ascii=False, date_format="iso")


profitable_categories = profitable_cashback_categories
phone_search = search_phone_numbers
person_transfers_search = search_person_transfers
