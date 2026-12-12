from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "operations.xlsx"
SETTINGS_PATH = PROJECT_ROOT / "user_settings.json"
LOG_DIR = PROJECT_ROOT / "logs"

COLUMNS = [
    "Дата операции", "Дата платежа", "Номер карты", "Статус",
    "Сумма операции", "Валюта операции", "Сумма платежа",
    "Валюта платежа", "Кэшбэк", "Категория", "MCC", "Описание",
    "Бонусы (включая кэшбэк)", "Округление на инвесткопилку",
    "Сумма операции с округлением",
]


def get_logger(name: str) -> logging.Logger:
    """Создает логгер с записью в общий файл проекта."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(LOG_DIR / "app.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        ))
        logger.addHandler(handler)
    return logger


logger = get_logger(__name__)


def _parse_one_datetime(value: Any) -> pd.Timestamp:
    if pd.isna(value):
        return pd.NaT
    if isinstance(value, (pd.Timestamp,)):
        return value
    text = str(value).strip()
    try:
        # ISO-формат YYYY-MM-DD не должен ошибочно читаться как DD-MM-YYYY.
        if len(text) >= 10 and text[4] == "-":
            return pd.to_datetime(text, errors="coerce", dayfirst=False)
        return pd.to_datetime(text, errors="coerce", dayfirst=True)
    except (ValueError, TypeError):
        return pd.NaT


def parse_datetime_series(values: pd.Series) -> pd.Series:
    """Разбирает даты ISO и ДД.ММ.ГГГГ без неоднозначности dayfirst."""
    return values.apply(_parse_one_datetime)


def parse_date(value: str | None) -> pd.Timestamp:
    """Преобразует дату ISO или ДД.ММ.ГГГГ в Timestamp."""
    if value is None:
        return pd.Timestamp.today().normalize()
    parsed = _parse_one_datetime(value)
    if pd.isna(parsed):
        raise ValueError(f"Не удалось распознать дату: {value!r}")
    return parsed


def load_transactions(file_path: str | Path | None = None) -> pd.DataFrame:
    """Загружает операции из Excel и приводит даты и суммы к нужным типам."""
    path = Path(file_path) if file_path else DATA_PATH
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    try:
        df = pd.read_excel(path)
    except FileNotFoundError:
        logger.exception("Файл с операциями не найден: %s", path)
        raise
    except Exception:
        logger.exception("Не удалось прочитать файл: %s", path)
        raise

    missing = [column for column in COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"В Excel отсутствуют обязательные столбцы: {missing}")

    df = df.copy()
    df["Дата операции"] = parse_datetime_series(df["Дата операции"])
    df["Дата платежа"] = parse_datetime_series(df["Дата платежа"])
    for column in ("Сумма операции", "Сумма платежа"):
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0.0)
    df["Категория"] = df["Категория"].fillna("Без категории").astype(str)
    df["Описание"] = df["Описание"].fillna("").astype(str)
    df["Номер карты"] = df["Номер карты"].fillna("").astype(str)
    logger.info("Загружено %s строк из %s", len(df), path)
    return df


def load_user_settings(file_path: str | Path | None = None) -> dict[str, Any]:
    """Читает пользовательские настройки; при ошибке использует значения по умолчанию."""
    path = Path(file_path) if file_path else SETTINGS_PATH
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    defaults: dict[str, Any] = {
        "user_currencies": ["USD", "EUR"],
        "user_stocks": ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"],
    }
    try:
        with path.open("r", encoding="utf-8") as file:
            settings = json.load(file)
        currencies = settings.get("user_currencies", defaults["user_currencies"])
        stocks = settings.get("user_stocks", defaults["user_stocks"])
        if not isinstance(currencies, list) or not all(isinstance(x, str) for x in currencies):
            raise ValueError("user_currencies должен быть списком строк")
        if not isinstance(stocks, list) or not all(isinstance(x, str) for x in stocks):
            raise ValueError("user_stocks должен быть списком строк")
        return {"user_currencies": currencies, "user_stocks": stocks}
    except (FileNotFoundError, json.JSONDecodeError, ValueError) as error:
        logger.warning("Не удалось прочитать настройки %s: %s", path, error)
        return defaults


def successful_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Возвращает только успешно проведенные операции."""
    if "Статус" not in df.columns:
        return df.copy()
    return df[df["Статус"].astype(str).str.upper().eq("OK")].copy()
