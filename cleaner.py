"""
cleaner.py — Этап 2 (Transform): очистка и обогащение сырых данных.

Что делает:
  1. Чистит текстовые поля от HTML-тегов (<highlighttext> и пр.) и сущностей.
  2. Приводит зарплаты к единой валюте — тенге (KZT) — по таблице курсов.
  3. Обрабатывает пропуски в зарплате (стратегия настраивается параметром).
  4. Извлекает ключевые навыки (SQL, Python, BI, Linux, …) из текста и
     записывает их и как булевы признаки, и как список (для нормализации в БД).

Вход:  astana_analyst_vacancies.csv  (результат parser.py)
Выход: astana_analyst_vacancies_cleaned.csv
"""
import re
import html
import logging

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("cleaner")

INPUT_CSV = "hh_it_vacancies.csv"
OUTPUT_CSV = "hh_it_vacancies_cleaned.csv"

# --- Курсы валют к тенге (KZT). ПРИБЛИЗИТЕЛЬНЫЕ значения — обновите при необходимости.
#     Для production курсы лучше тянуть из https://api.hh.ru/dictionaries (раздел 'currency').
RATES_TO_KZT = {
    "KZT": 1.0,
    "RUR": 5.4,    # российский рубль (в HH код валюты — RUR)
    "RUB": 5.4,
    "USD": 480.0,
    "EUR": 520.0,
    "BYR": 150.0,  # белорусский рубль
    "BYN": 150.0,
    "UAH": 12.0,
    "KGS": 5.5,
    "UZS": 0.038,
    "AZN": 280.0,
    "GEL": 175.0,
}

# --- Словарь навыков: канон → список регулярных шаблонов (поиск без учёта регистра).
SKILL_PATTERNS = {
    "SQL":        [r"\bsql\b", r"postgres", r"mysql", r"\bt-?sql\b", r"\bpl/?sql\b",
                   r"oracle", r"clickhouse"],
    "Python":     [r"\bpython\b", r"\bpandas\b", r"\bnumpy\b"],
    "Excel":      [r"\bexcel\b", r"google\s*sheets", r"гугл.?таблиц"],
    "Power BI":   [r"power\s*bi"],
    "Tableau":    [r"\btableau\b"],
    "BI":         [r"\bbi\b", r"power\s*bi", r"\btableau\b", r"\bqlik", r"\bsuperset\b",
                   r"\bmetabase\b", r"\blooker\b", r"datalens"],
    "Linux":      [r"\blinux\b", r"\bunix\b", r"\bbash\b", r"\bshell\b"],
    "Git":        [r"\bgit\b", r"github", r"gitlab"],
    "ETL":        [r"\betl\b", r"airflow", r"\bdwh\b", r"\bdbt\b"],
    "Statistics": [r"статистик", r"\bstatistic", r"a/b", r"а/б\s?тест"],
}

HTML_TAG_RE = re.compile(r"<[^>]+>")
SPACES_RE = re.compile(r"\s+")


def strip_html(text):
    """Удаляем HTML-теги и декодируем сущности (&amp; → &)."""
    if not isinstance(text, str):
        return ""
    text = HTML_TAG_RE.sub(" ", text)
    text = html.unescape(text)
    return SPACES_RE.sub(" ", text).strip()


def to_kzt(amount, currency):
    """Конвертация суммы в тенге. None, если сумма/валюта неизвестны."""
    if pd.isna(amount) or pd.isna(currency):
        return None
    rate = RATES_TO_KZT.get(str(currency).upper())
    if rate is None:
        log.warning("Неизвестная валюта %r — пропускаю конвертацию", currency)
        return None
    return round(float(amount) * rate, 2)


def extract_skills(text: str) -> list:
    """Возвращает список найденных в тексте канонических навыков."""
    low = text.lower()
    return [skill for skill, patterns in SKILL_PATTERNS.items()
            if any(re.search(p, low) for p in patterns)]


def clean(df: pd.DataFrame, salary_strategy: str = "keep") -> pd.DataFrame:
    """
    Основная трансформация.
    salary_strategy:
        'keep'   — оставить пропуски зарплат как NULL (самый честный для аналитики);
        'median' — заполнить пропуски медианой (+ флаг salary_is_imputed);
        'drop'   — исключить строки без зарплаты.
    """
    # 1. HTML → чистый текст
    df["title_clean"] = df["name"].map(strip_html)
    df["requirement_clean"] = df["requirement"].map(strip_html)
    df["responsibility_clean"] = df["responsibility"].map(strip_html)

    # 2. Зарплаты → KZT
    df["salary_from_kzt"] = df.apply(lambda r: to_kzt(r["salary_from"], r["salary_currency"]), axis=1)
    df["salary_to_kzt"] = df.apply(lambda r: to_kzt(r["salary_to"], r["salary_currency"]), axis=1)
    # средняя «вилка»: среднее доступных границ (mean пропускает NaN)
    df["salary_avg_kzt"] = df[["salary_from_kzt", "salary_to_kzt"]].mean(axis=1)

    # 3. Пропуски в зарплате
    df["salary_is_imputed"] = False
    if salary_strategy == "median":
        median = df["salary_avg_kzt"].median()
        df["salary_is_imputed"] = df["salary_avg_kzt"].isna()
        df["salary_avg_kzt"] = df["salary_avg_kzt"].fillna(median)
    elif salary_strategy == "drop":
        df = df[df["salary_avg_kzt"].notna()].copy()

    # 4. Навыки
    skill_source = df["title_clean"] + " " + df["requirement_clean"] + " " + df["responsibility_clean"]
    df["skills_list"] = skill_source.map(extract_skills)
    df["skills"] = df["skills_list"].map(lambda lst: ";".join(lst))
    # булевы признаки по ключевым навыкам из ТЗ
    df["has_sql"] = df["skills_list"].map(lambda lst: "SQL" in lst)
    df["has_python"] = df["skills_list"].map(lambda lst: "Python" in lst)
    df["has_bi"] = df["skills_list"].map(lambda lst: "BI" in lst)
    df["has_linux"] = df["skills_list"].map(lambda lst: "Linux" in lst)

    # дата публикации → date
    df["published_date"] = pd.to_datetime(df["published_at"], errors="coerce", utc=True).dt.date
    return df


def main():
    log.info("Читаю %s", INPUT_CSV)
    df = pd.read_csv(INPUT_CSV)
    before = len(df)
    df = clean(df, salary_strategy="keep")

    cols = [
        "id", "title_clean", "employer_id", "employer_name",
        "area_id", "area_name", "experience",
        "professional_roles_ids", "professional_roles_names",
        "salary_from_kzt", "salary_to_kzt", "salary_avg_kzt",
        "salary_currency", "salary_gross", "salary_is_imputed",
        "has_sql", "has_python", "has_bi", "has_linux",
        "requirement_clean", "skills", "published_date", "url",
    ]
    df[cols].to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    log.info("Очистка завершена: %d → %d строк, файл %s", before, len(df), OUTPUT_CSV)


if __name__ == "__main__":
    main()
