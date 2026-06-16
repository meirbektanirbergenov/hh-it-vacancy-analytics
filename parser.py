"""
parser.py — Этап 1 (Extract): сбор всех ИТ-вакансий с HeadHunter API.

Скрипт обходит официальную ИТ-категорию HH (справочник professional_roles,
категория 11 «Информационные технологии») по всем её профессиональным ролям,
с обходом пагинации, и сохраняет сырые данные в CSV.

Регион задаётся переменной окружения HH_AREA (по умолчанию 40 — весь Казахстан;
159 — Астана, 160 — Алматы, 113 — Россия).

Учётные данные читаются из переменных окружения (.env), а НЕ хардкодятся.
"""
import os
import time
import logging

import requests
import pandas as pd

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("parser")

# --- Конфигурация ------------------------------------------------------------
CLIENT_ID = os.getenv("HH_CLIENT_ID")
CLIENT_SECRET = os.getenv("HH_CLIENT_SECRET")
USER_AGENT = os.getenv("HH_USER_AGENT", "HH Market Analyzer (example@example.com)")

AREA = int(os.getenv("HH_AREA", "40"))   # 40 = Казахстан, 159 = Астана, 113 = Россия
IT_CATEGORY_ID = "11"                     # «Информационные технологии» в /professional_roles
PER_PAGE = 100
MAX_PAGES = 20                            # HH отдаёт не более 2000 на запрос (20 × 100)
REQUEST_PAUSE = 0.3                       # пауза между запросами, чтобы не упереться в лимиты
OUTPUT_CSV = "hh_it_vacancies.csv"

TOKEN_URL = "https://hh.ru/oauth/token"
API_URL = "https://api.hh.ru/vacancies"
ROLES_URL = "https://api.hh.ru/professional_roles"


def get_app_token() -> str:
    """Авторизация приложения (grant_type=client_credentials) → access_token."""
    if not CLIENT_ID or not CLIENT_SECRET:
        raise RuntimeError(
            "HH_CLIENT_ID / HH_CLIENT_SECRET не заданы. "
            "Скопируйте .env.example в .env и впишите свои ключи."
        )
    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def get_it_roles() -> list:
    """Список (id, name) профессиональных ролей ИТ-категории из справочника HH."""
    data = requests.get(ROLES_URL, timeout=30).json()
    for cat in data.get("categories", []):
        if cat.get("id") == IT_CATEGORY_ID:
            return [(r["id"], r["name"]) for r in cat.get("roles", [])]
    return []


def _extract_vacancy(item: dict) -> dict:
    """Достаём из «сырого» JSON только нужные поля одной вакансии."""
    salary = item.get("salary") or {}
    employer = item.get("employer") or {}
    snippet = item.get("snippet") or {}
    experience = item.get("experience") or {}
    area = item.get("area") or {}
    roles = item.get("professional_roles") or []
    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "employer_id": employer.get("id"),
        "employer_name": employer.get("name"),
        "salary_from": salary.get("from"),       # «начальная» зарплата
        "salary_to": salary.get("to"),
        "salary_currency": salary.get("currency"),
        "salary_gross": salary.get("gross"),
        "experience": experience.get("name"),
        "area_id": area.get("id"),
        "area_name": area.get("name"),
        # роли могут содержать запятые в названии — разделяем точкой с запятой
        "professional_roles_ids": ";".join(str(r.get("id")) for r in roles),
        "professional_roles_names": ";".join(str(r.get("name")) for r in roles),
        "published_at": item.get("published_at"),
        "requirement": snippet.get("requirement"),
        "responsibility": snippet.get("responsibility"),
        "url": item.get("alternate_url"),
    }


def parse_it_vacancies(token: str) -> pd.DataFrame:
    """Сбор вакансий по всем ИТ-ролям с обходом пагинации."""
    headers = {"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT}
    roles = get_it_roles()
    log.info("ИТ-ролей в категории %s: %d. Регион area=%s", IT_CATEGORY_ID, len(roles), AREA)

    rows = []
    for role_id, role_name in roles:
        for page in range(MAX_PAGES):
            params = {
                "professional_role": role_id,
                "area": AREA,
                "per_page": PER_PAGE,
                "page": page,
            }
            resp = requests.get(API_URL, headers=headers, params=params, timeout=30)
            if resp.status_code != 200:
                log.warning("HTTP %s (роль %s, стр. %s) — пропускаю", resp.status_code, role_id, page)
                break
            payload = resp.json()
            items = payload.get("items", [])
            if not items:
                break
            rows.extend(_extract_vacancy(it) for it in items)
            if page >= payload.get("pages", 1) - 1:
                break
            time.sleep(REQUEST_PAUSE)
        log.info("Роль %-4s %-45s собрано всего строк: %d", role_id, role_name, len(rows))

    # одна вакансия попадает под несколько ролей — убираем дубликаты
    df = pd.DataFrame(rows).drop_duplicates(subset="id").reset_index(drop=True)
    return df


def main() -> None:
    log.info("Получение токена OAuth2…")
    token = get_app_token()
    log.info("Авторизация успешна. Начинаю сбор ИТ-вакансий…")
    df = parse_it_vacancies(token)
    df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    log.info("Готово. Уникальных ИТ-вакансий: %d → %s", len(df), OUTPUT_CSV)


if __name__ == "__main__":
    main()
