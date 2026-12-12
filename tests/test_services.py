import json

import pandas as pd
import pytest

from src.services import (
    investment_bank, profitable_cashback_categories, simple_search,
    search_phone_numbers, search_person_transfers,
)


def test_investment_bank_for_all_limits_and_month_filter():
    rows = [
        {"Дата операции": "2021-12-01", "Сумма операции": -1712},
        {"Дата операции": "2021-12-02", "Сумма операции": -100},
        {"Дата операции": "2021-12-03", "Сумма операции": 1200},
        {"Дата операции": "2021-11-02", "Сумма операции": -1712},
    ]
    assert investment_bank("2021-12", rows, 50) == 38
    assert investment_bank("2021-12", rows, 10) == 8
    assert investment_bank("2021-12", rows, 100) == 88
    with pytest.raises(ValueError):
        investment_bank("2021-12", rows, 20)


def test_simple_search_case_insensitive_in_description_and_category():
    df = pd.DataFrame([
        {"Категория": "Связь", "Описание": "Я МТС"},
        {"Категория": "Еда", "Описание": "Кафе"},
        {"Категория": "МТС услуги", "Описание": "Платеж"},
    ])
    result = json.loads(simple_search(df, "мтс"))
    assert len(result) == 2


def test_phone_search_finds_formatted_and_unformatted_numbers():
    df = pd.DataFrame([
        {"Категория": "Связь", "Описание": "МТС +7 (900) 000-00-00"},
        {"Категория": "Связь", "Описание": "Оплата 89000000000"},
        {"Категория": "Связь", "Описание": "Обычная покупка 12345678901"},
    ])
    result = json.loads(search_phone_numbers(df))
    assert len(result) == 2


def test_person_transfer_search_requires_category_and_name_initial():
    df = pd.DataFrame([
        {"Категория": "Переводы", "Описание": "Перевод Валерий А."},
        {"Категория": "Переводы", "Описание": "Сергей З."},
        {"Категория": "Переводы", "Описание": "Оплата услуг"},
        {"Категория": "Еда", "Описание": "Артем П."},
    ])
    result = json.loads(search_person_transfers(df))
    assert len(result) == 2


def test_cashback_categories_sorted_and_month_filtered():
    df = pd.DataFrame([
        {"Дата операции": "2021-12-01", "Сумма платежа": -10000, "Категория": "Еда", "Статус": "OK"},
        {"Дата операции": "2021-12-02", "Сумма платежа": -5000, "Категория": "Транспорт", "Статус": "OK"},
        {"Дата операции": "2021-12-03", "Сумма платежа": -3000, "Категория": "Аптеки", "Статус": "OK"},
        {"Дата операции": "2021-11-03", "Сумма платежа": -90000, "Категория": "Магазины", "Статус": "OK"},
        {"Дата операции": "2021-12-04", "Сумма платежа": -90000, "Категория": "FAILED", "Статус": "FAILED"},
    ])
    result = json.loads(profitable_cashback_categories(df, 2021, 12))
    assert list(result) == ["Еда", "Транспорт", "Аптеки"]
    assert result["Еда"] == 100
