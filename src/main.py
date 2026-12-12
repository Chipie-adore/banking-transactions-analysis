from __future__ import annotations

import argparse

from .utils import load_transactions, successful_transactions
from .views import main_page
from .events import events_page
from .services import (
    profitable_cashback_categories, investment_bank, simple_search,
    search_phone_numbers, search_person_transfers,
)
from .reports import spending_by_category, spending_by_weekday, spending_by_workday


def main() -> None:
    parser = argparse.ArgumentParser(description="Анализ банковских операций")
    parser.add_argument("--date", default="2021-12-31 23:59:59", help="Дата и время YYYY-MM-DD HH:MM:SS")
    parser.add_argument("--period", default="M", choices=["W", "M", "Y", "ALL"])
    args = parser.parse_args()

    print("\n=== ГЛАВНАЯ СТРАНИЦА ===")
    print(main_page(args.date))
    print("\n=== СОБЫТИЯ ===")
    print(events_page(args.date, args.period))

    transactions = successful_transactions(load_transactions())
    print("\n=== СЕРВИСЫ ===")
    print("Выгодные категории кешбэка:")
    print(profitable_cashback_categories(transactions, int(args.date[:4]), int(args.date[5:7])))
    service_rows = transactions[["Дата операции", "Сумма операции"]].copy()
    service_rows["Дата операции"] = service_rows["Дата операции"].dt.strftime("%Y-%m-%d")
    service_rows = service_rows.to_dict(orient="records")
    selected_month = args.date[:7]
    print("Инвесткопилка:", investment_bank(selected_month, service_rows, 50), "руб.")
    print("Пример поиска по слову 'МТС':")
    print(simple_search(transactions, "МТС")[:1000])
    print("Операции с телефонами:")
    print(search_phone_numbers(transactions)[:1000])
    print("Переводы физлицам:")
    print(search_person_transfers(transactions)[:1000])

    print("\n=== ОТЧЕТЫ ===")
    print(spending_by_category(transactions, "Супермаркеты", args.date[:10]).head().to_string(index=False))
    print(spending_by_weekday(transactions, args.date[:10]).to_string(index=False))
    print(spending_by_workday(transactions, args.date[:10]).to_string(index=False))


if __name__ == "__main__":
    main()
