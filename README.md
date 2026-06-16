# Анализ ИТ-рынка труда Казахстана — аналитический конвейер

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.2-150458?logo=pandas&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?logo=powerbi&logoColor=black)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

Автоматизированный ETL-конвейер: сбор **всех ИТ-вакансий** с **HeadHunter API**
(официальная ИТ-категория, 25 профессиональных ролей, весь Казахстан), очистка и
нормализация данных на **Python/Pandas**, загрузка в реляционную БД **PostgreSQL**
(схема «снежинка») и визуализация в **Power BI**.

> Учебно-портфельный проект. Демонстрирует навыки работы с API (OAuth2),
> трансформации данных (Pandas), проектирования БД (нормализация, связи
> «многие-ко-многим») и аналитического SQL.

---

## Результаты и выводы

Данные: **2 367 ИТ-вакансий** от **1 229 работодателей** в **37 городах**
Казахстана, 25 профессиональных ролей (HeadHunter, июнь 2026).

![Дашборд: роли, начальная зарплата, навыки, города](dashboard.png)

**Ключевые наблюдения:**

- **Рынок — это два города.** Алматы (1 353 вакансии, 57 %) и Астана (633, 27 %)
  дают вместе ~84 % всех ИТ-вакансий страны; остальные 35 городов — «длинный хвост».
- **Самые востребованные роли** — разработчики (394), дизайнеры (268),
  руководители проектов (229) и техподдержка (222).
- **Деньги растут к управлению.** Средняя начальная зарплата: тимлид разработки
  ≈ **1.14 млн ₸**, CTO ≈ **876 тыс**, дата-сайентист ≈ **710 тыс**; рядовой
  разработчик ≈ **595 тыс**.
- **SQL — навык №1 во всём ИТ.** SQL встречается в 205 вакансиях, опережая
  Python (97), Excel (89) и Linux (82) — базовый must-have не только для аналитиков.
- **Рынок «закрыт» по деньгам.** Зарплата указана лишь в **37 %** вакансий,
  начальная — в **34 %**.

> Оговорка: HH относит к ИТ-категории и смежные роли (дизайнеры, менеджеры
> продукта, арт-директора) — они включены в выборку как есть.

---

## Стек

| Этап | Технология |
| --- | --- |
| Сбор (Extract) | Python, `requests`, HH API (OAuth2 Client Credentials, professional_roles) |
| Очистка (Transform) | Python, `pandas` |
| Хранение (Load) | PostgreSQL, `SQLAlchemy` + `psycopg2` |
| Аналитика | SQL |
| Визуализация (BI) | Power BI |

## Структура репозитория

```
.
├── parser.py        # Этап 1 — сбор всех ИТ-вакансий с HH API
├── cleaner.py       # Этап 2 — очистка, конвертация валют, извлечение навыков
├── database.sql     # Этап 3 — DDL: создание таблиц (схема «снежинка»)
├── load_to_db.py    # Этап 3 — загрузка очищенных данных в PostgreSQL
├── analysis.sql     # Этап 4 — аналитические SQL-запросы
├── dashboard.png    # Этап 5 — скриншот итогового дашборда (Power BI)
├── requirements.txt
├── .env.example     # шаблон переменных окружения (без секретов)
├── LICENSE
└── README.md
```

## Схема базы данных

Факт-таблица `vacancies`, нормализованные измерения (`employers`, `areas`,
`experience_levels`, `professional_roles`) и две связи «многие-ко-многим»:
`vacancy_skills` (навыки) и `vacancy_roles` (ИТ-роли).

```mermaid
erDiagram
    employers           ||--o{ vacancies       : "нанимает"
    areas               ||--o{ vacancies       : "город"
    experience_levels   ||--o{ vacancies       : "опыт"
    vacancies           ||--o{ vacancy_skills  : "содержит"
    skills              ||--o{ vacancy_skills  : "входит в"
    vacancies           ||--o{ vacancy_roles   : "относится к"
    professional_roles  ||--o{ vacancy_roles   : "роль"

    vacancies          { bigint  vacancy_id PK
                         bigint  employer_id FK
                         integer experience_id FK
                         integer area_id FK
                         numeric salary_min
                         numeric salary_max
                         numeric salary_avg }
    professional_roles { integer role_id PK
                         text    name }
    skills             { serial  skill_id PK
                         text    skill_name }
```

---

## Запуск

### 0. Предварительные требования
- Python 3.10+
- PostgreSQL 14+
- Одобренное приложение HH с ключами OAuth2 (`Client ID` / `Client Secret`)

### 1. Установка зависимостей
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Переменные окружения
```bash
copy .env.example .env          # Linux/macOS: cp .env.example .env
```
Впишите `HH_CLIENT_ID`, `HH_CLIENT_SECRET`, `DATABASE_URL` и при необходимости
`HH_AREA` (40 = Казахстан, 159 = Астана, 113 = Россия). Файл `.env` в `.gitignore`.

### 3–4. Сбор и очистка
```bash
python parser.py    # → hh_it_vacancies.csv (сырые данные)
python cleaner.py   # → hh_it_vacancies_cleaned.csv
```

### 5. База данных
```bash
psql -U postgres -c "CREATE DATABASE hh_analytics;"
psql -U postgres -d hh_analytics -f database.sql
python load_to_db.py
```

### 6. Аналитика
```bash
psql -U postgres -d hh_analytics -f analysis.sql
```
Запросы: востребованность ролей, начальная зарплата по ролям, топ навыков,
зарплата по опыту, вакансии по городам, топ работодателей.

### 7. Визуализация (Power BI)
Подключитесь к PostgreSQL (`localhost` / `hh_analytics`), загрузите таблицы и
постройте 4 визуала:
- **столбчатая** — востребованность ролей (`Count` по `vacancy_roles`);
- **столбчатая** — средняя начальная зарплата (`Average` of `vacancies.salary_min`) по роли;
- **столбчатая** — частота навыков (`Count` по `vacancy_skills`);
- **круговая** — доли городов (`Count` по `vacancies`, измерение `areas`).

Сохраните скриншот как `dashboard.png`.

---

## Безопасность

- Секреты (`Client Secret`, пароль БД) — только в `.env` (в `.gitignore`).
  В репозиторий идёт лишь `.env.example` с заглушками.
- Если `Client Secret` засветился — перевыпустите его в
  [кабинете разработчика HH](https://dev.hh.ru/admin).
