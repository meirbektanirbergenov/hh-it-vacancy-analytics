"""
load_to_db.py — Этап 3 (Load): загрузка очищенных данных в PostgreSQL.

Читает hh_it_vacancies_cleaned.csv и наполняет нормализованные таблицы
(employers, areas, experience_levels, professional_roles, skills, vacancies,
vacancy_skills, vacancy_roles), созданные скриптом database.sql.

Идемпотентно: повторный запуск не плодит дубликаты (INSERT ... ON CONFLICT).

Параметры подключения — из переменной окружения DATABASE_URL, например:
    postgresql+psycopg2://postgres:postgres@localhost:5432/hh_analytics

Перед запуском:
    1) pip install -r requirements.txt
    2) psql -U postgres -c "CREATE DATABASE hh_analytics;"
    3) psql -U postgres -d hh_analytics -f database.sql
    4) python load_to_db.py
"""
import os
import logging

import pandas as pd
from sqlalchemy import create_engine, text

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("load")

INPUT_CSV = "hh_it_vacancies_cleaned.csv"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/hh_analytics",
)


def _split(value) -> list:
    """'a;b;c' или одиночное число → список токенов. Терпимо к int/float/NaN."""
    if value is None:
        return []
    s = str(value).strip()
    if not s or s.lower() == "nan":
        return []
    return [p.strip() for p in s.split(";") if p.strip()]


def _to_bool(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no", ""):
        return False
    return None


def _int_or_none(value):
    if value is None:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def load():
    df = pd.read_csv(INPUT_CSV)
    df = df.astype(object).where(pd.notna(df), None)  # NaN → None для драйвера БД
    engine = create_engine(DATABASE_URL)

    with engine.begin() as conn:
        # 1. employers ------------------------------------------------------
        employers = (df[["employer_id", "employer_name"]]
                     .dropna(subset=["employer_id"]).drop_duplicates("employer_id"))
        for _, r in employers.iterrows():
            conn.execute(
                text("INSERT INTO employers (employer_id, name) VALUES (:id, :name) "
                     "ON CONFLICT (employer_id) DO NOTHING"),
                {"id": int(r.employer_id), "name": r.employer_name},
            )

        # 2. areas ----------------------------------------------------------
        areas = (df[["area_id", "area_name"]]
                 .dropna(subset=["area_id"]).drop_duplicates("area_id"))
        for _, r in areas.iterrows():
            conn.execute(
                text("INSERT INTO areas (area_id, name) VALUES (:id, :name) "
                     "ON CONFLICT (area_id) DO NOTHING"),
                {"id": _int_or_none(r.area_id), "name": r.area_name},
            )

        # 3. experience_levels ---------------------------------------------
        for exp in [e for e in df["experience"].unique() if e is not None]:
            conn.execute(
                text("INSERT INTO experience_levels (name) VALUES (:name) "
                     "ON CONFLICT (name) DO NOTHING"),
                {"name": exp},
            )
        exp_map = {row.name: row.experience_id
                   for row in conn.execute(text("SELECT experience_id, name FROM experience_levels"))}

        # 4. professional_roles (id + name из параллельных списков) ----------
        role_name_by_id = {}
        for _, r in df.iterrows():
            ids, names = _split(r["professional_roles_ids"]), _split(r["professional_roles_names"])
            for i, rid in enumerate(ids):
                role_name_by_id[int(float(rid))] = names[i] if i < len(names) else str(rid)
        for rid, nm in role_name_by_id.items():
            conn.execute(
                text("INSERT INTO professional_roles (role_id, name) VALUES (:id, :name) "
                     "ON CONFLICT (role_id) DO NOTHING"),
                {"id": rid, "name": nm},
            )

        # 5. skills ---------------------------------------------------------
        all_skills = sorted({s for v in df["skills"] for s in _split(v)})
        for sk in all_skills:
            conn.execute(
                text("INSERT INTO skills (skill_name) VALUES (:name) "
                     "ON CONFLICT (skill_name) DO NOTHING"),
                {"name": sk},
            )
        skill_map = {row.skill_name: row.skill_id
                     for row in conn.execute(text("SELECT skill_id, skill_name FROM skills"))}

        # 6. vacancies + мосты vacancy_skills / vacancy_roles ---------------
        for _, r in df.iterrows():
            conn.execute(
                text("""INSERT INTO vacancies
                        (vacancy_id, employer_id, experience_id, area_id, title,
                         salary_min, salary_max, salary_avg, salary_currency,
                         salary_gross, published_date, url)
                        VALUES (:id, :emp, :exp, :area, :title, :smin, :smax, :savg,
                                :cur, :gross, :pub, :url)
                        ON CONFLICT (vacancy_id) DO NOTHING"""),
                {
                    "id": int(r["id"]),
                    "emp": _int_or_none(r["employer_id"]),
                    "exp": exp_map.get(r["experience"]),
                    "area": _int_or_none(r["area_id"]),
                    "title": r["title_clean"],
                    "smin": r["salary_from_kzt"],
                    "smax": r["salary_to_kzt"],
                    "savg": r["salary_avg_kzt"],
                    "cur": r["salary_currency"],
                    "gross": _to_bool(r["salary_gross"]),
                    "pub": r["published_date"],
                    "url": r["url"],
                },
            )
            for sk in _split(r["skills"]):
                conn.execute(
                    text("INSERT INTO vacancy_skills (vacancy_id, skill_id) VALUES (:v, :s) "
                         "ON CONFLICT DO NOTHING"),
                    {"v": int(r["id"]), "s": skill_map[sk]},
                )
            for rid in _split(r["professional_roles_ids"]):
                conn.execute(
                    text("INSERT INTO vacancy_roles (vacancy_id, role_id) VALUES (:v, :r) "
                         "ON CONFLICT DO NOTHING"),
                    {"v": int(r["id"]), "r": int(float(rid))},
                )

    log.info("Загрузка завершена: %d вакансий, %d ролей, %d навыков.",
             len(df), len(role_name_by_id), len(all_skills))


if __name__ == "__main__":
    load()
