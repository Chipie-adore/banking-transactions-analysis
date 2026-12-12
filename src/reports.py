from __future__ import annotations

import json
from functools import wraps
from pathlib import Path
from typing import Callable

import pandas as pd

from .utils import PROJECT_ROOT, parse_datetime_series, parse_date

REPORTS_DIR = PROJECT_ROOT / "reports_output"


def save_report(func: Callable | str | None = None, *, filename: str | None = None):
    """Сохраняет результат отчета в CSV; поддерживает @save_report и @save_report('имя.csv')."""
    if isinstance(func, str):
        if filename is not None:
            raise TypeError("Имя файла передано дважды")
        filename = func
        func = None

    def decorator(report_func: Callable):
        @wraps(report_func)
        def wrapper(*args, **kwargs):
            try:
                result = report_func(*args, **kwargs)
                REPORTS_DIR.mkdir(parents=True, exist_ok=True)
                output_name = filename or f"{report_func.__name__}.csv"
                output_path = REPORTS_DIR / Path(output_name).name
                if isinstance(result, pd.DataFrame):
                    result.to_csv(output_path, index=False, encoding="utf-8-sig")
                else:
                    output_path.write_text(
                        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
                    )
                return result
            except Exception:
                import logging
                logging.getLogger(__name__).exception(
                    "Ошибка формирования или сохранения отчета %s", report_func.__name__
                )
                raise
        return wrapper

    return decorator(func) if callable(func) else decorator


def _period_bounds(date: str | None) -> tuple[pd.Timestamp, pd.Timestamp]:
    end_date = parse_date(date)
    end = end_date.normalize() + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
    start = end.normalize() - pd.DateOffset(months=3)
    return start.normalize(), end


def _prepare_period(transactions: pd.DataFrame, date: str | None) -> pd.DataFrame:
    """Оставляет успешные расходы за три месяца, включая весь последний день."""
    required = {"Дата операции", "Сумма платежа", "Категория"}
    missing = required.difference(transactions.columns)
    if missing:
        raise ValueError(f"В датафрейме отсутствуют столбцы: {sorted(missing)}")

    df = transactions.copy()
    df["Дата операции"] = parse_datetime_series(df["Дата операции"])
    df["Сумма платежа"] = pd.to_numeric(df["Сумма платежа"], errors="coerce").fillna(0)
    if "Статус" in df.columns:
        df = df[df["Статус"].astype(str).str.upper().eq("OK")]

    start, end = _period_bounds(date)
    return df[
        df["Дата операции"].between(start, end, inclusive="both")
        & (df["Сумма платежа"] < 0)
    ].copy()


@save_report
def spending_by_category(
    transactions: pd.DataFrame, category: str, date: str | None = None
) -> pd.DataFrame:
    """Возвращает операции расходов выбранной категории за последние три месяца."""
    df = _prepare_period(transactions, date)
    return df[df["Категория"].astype(str).str.casefold() == category.casefold()].copy()


@save_report(filename="spending_by_weekday.csv")
def spending_by_weekday(
    transactions: pd.DataFrame, date: str | None = None
) -> pd.DataFrame:
    """Возвращает средние дневные расходы для каждого дня недели за три месяца."""
    df = _prepare_period(transactions, date)
    names = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    start, end = _period_bounds(date)
    calendar = pd.date_range(start.normalize(), end.normalize(), freq="D")

    df["Дата"] = df["Дата операции"].dt.normalize()
    daily_totals = df.assign(расходы=df["Сумма платежа"].abs()).groupby("Дата")["расходы"].sum()
    daily = daily_totals.reindex(calendar, fill_value=0.0)
    averages = daily.groupby(daily.index.dayofweek).mean().reindex(range(7), fill_value=0)
    return pd.DataFrame({"День недели": names, "Средние траты": averages.round(2).values})


@save_report(filename="spending_by_workday.csv")
def spending_by_workday(
    transactions: pd.DataFrame, date: str | None = None
) -> pd.DataFrame:
    """Возвращает средние дневные расходы в рабочие и выходные дни за три месяца."""
    df = _prepare_period(transactions, date)
    labels = ["Рабочий день", "Выходной день"]
    start, end = _period_bounds(date)
    calendar = pd.date_range(start.normalize(), end.normalize(), freq="D")

    df["Дата"] = df["Дата операции"].dt.normalize()
    daily_totals = df.assign(расходы=df["Сумма платежа"].abs()).groupby("Дата")["расходы"].sum()
    daily = daily_totals.reindex(calendar, fill_value=0.0)
    day_types = pd.Series(
        ["Выходной день" if day.dayofweek >= 5 else "Рабочий день" for day in calendar],
        index=calendar,
    )
    averages = daily.groupby(day_types).mean().reindex(labels, fill_value=0)
    return pd.DataFrame({"Тип дня": labels, "Средние траты": averages.round(2).values})
