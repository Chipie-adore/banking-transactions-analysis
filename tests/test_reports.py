import pandas as pd

from src.reports import (
    REPORTS_DIR, save_report, spending_by_category,
    spending_by_weekday, spending_by_workday,
)


def sample():
    return pd.DataFrame({
        "Дата операции": [
            "2021-12-01 10:00:00", "2021-12-04 15:30:00", "2021-12-06 12:00:00",
            "31.12.2021 18:30:00", "2021-09-01 12:00:00", "2021-12-31 23:59:00",
        ],
        "Сумма платежа": [-100, -200, -300, -400, -900, -50],
        "Категория": ["Еда", "Еда", "Транспорт", "Еда", "Еда", "Еда"],
        "Статус": ["OK", "OK", "OK", "OK", "OK", "FAILED"],
    })


def test_reports_include_entire_end_date_and_exclude_failed():
    df = sample()
    result = spending_by_category(df, "Еда", "2021-12-31")
    assert len(result) == 3
    assert result["Сумма платежа"].abs().sum() == 700


def test_reports_return_all_weekdays_and_workday_types():
    df = sample()
    weekdays = spending_by_weekday(df, "2021-12-31")
    workdays = spending_by_workday(df, "2021-12-31")
    assert len(weekdays) == 7
    assert weekdays["День недели"].tolist()[0] == "Понедельник"
    assert workdays["Тип дня"].tolist() == ["Рабочий день", "Выходной день"]
    assert (weekdays["Средние траты"] >= 0).all()


def test_report_decorator_accepts_custom_filename():
    @save_report("custom_report.csv")
    def make_report():
        return pd.DataFrame({"value": [1, 2]})

    make_report()
    assert (REPORTS_DIR / "custom_report.csv").exists()
    (REPORTS_DIR / "custom_report.csv").unlink()


def test_category_report_default_filename():
    spending_by_category(sample(), "Еда", "2021-12-31")
    assert (REPORTS_DIR / "spending_by_category.csv").exists()
