-- database.sql — Этап 3 (Load): DDL для аналитической БД hh_analytics.
--
-- Схема «снежинка»: факт-таблица vacancies + нормализованные измерения
-- (employers, experience_levels, areas, professional_roles) и две связи
-- «многие-ко-многим»: vacancy_skills (навыки) и vacancy_roles (ИТ-роли).
--
--   employers ─┐                         ┌─ professional_roles
--   areas ─────┤                         │
--   experience ┼─< vacancies >─┬─ vacancy_roles
--   skills ────┴─< vacancy_skills
--
-- Запуск:
--   1) psql -U postgres -c "CREATE DATABASE hh_analytics;"
--   2) psql -U postgres -d hh_analytics -f database.sql

-- На чистый прогон пересоздаём таблицы (порядок важен из-за внешних ключей):
DROP TABLE IF EXISTS vacancy_skills CASCADE;
DROP TABLE IF EXISTS vacancy_roles CASCADE;
DROP TABLE IF EXISTS vacancies CASCADE;
DROP TABLE IF EXISTS skills CASCADE;
DROP TABLE IF EXISTS professional_roles CASCADE;
DROP TABLE IF EXISTS employers CASCADE;
DROP TABLE IF EXISTS experience_levels CASCADE;
DROP TABLE IF EXISTS areas CASCADE;

-- 1. Измерение: работодатели --------------------------------------------------
CREATE TABLE employers (
    employer_id BIGINT PRIMARY KEY,
    name        TEXT NOT NULL
);

-- 2. Измерение: города/регионы (id из справочника HH) -------------------------
CREATE TABLE areas (
    area_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL
);

-- 3. Измерение: уровни опыта --------------------------------------------------
CREATE TABLE experience_levels (
    experience_id SERIAL PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE
);

-- 4. Измерение: ИТ-роли (id из справочника HH professional_roles) -------------
CREATE TABLE professional_roles (
    role_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL
);

-- 5. Факт-таблица: вакансии ---------------------------------------------------
CREATE TABLE vacancies (
    vacancy_id      BIGINT PRIMARY KEY,
    employer_id     BIGINT  REFERENCES employers(employer_id),
    experience_id   INTEGER REFERENCES experience_levels(experience_id),
    area_id         INTEGER REFERENCES areas(area_id),
    title           TEXT NOT NULL,
    salary_min      NUMERIC(12, 2),    -- «начальная» зарплата в тенге (KZT); NULL если нет
    salary_max      NUMERIC(12, 2),    -- верх «вилки» в KZT
    salary_avg      NUMERIC(12, 2),    -- средняя «вилка» в KZT (для аналитики)
    salary_currency TEXT,
    salary_gross    BOOLEAN,
    published_date  DATE,
    url             TEXT
);

-- 6. Измерение: навыки + связь «многие-ко-многим» -----------------------------
CREATE TABLE skills (
    skill_id   SERIAL PRIMARY KEY,
    skill_name TEXT NOT NULL UNIQUE
);

CREATE TABLE vacancy_skills (
    vacancy_id BIGINT  REFERENCES vacancies(vacancy_id) ON DELETE CASCADE,
    skill_id   INTEGER REFERENCES skills(skill_id)      ON DELETE CASCADE,
    PRIMARY KEY (vacancy_id, skill_id)
);

-- 7. Связь «многие-ко-многим»: вакансии ↔ ИТ-роли -----------------------------
CREATE TABLE vacancy_roles (
    vacancy_id BIGINT  REFERENCES vacancies(vacancy_id)        ON DELETE CASCADE,
    role_id    INTEGER REFERENCES professional_roles(role_id)  ON DELETE CASCADE,
    PRIMARY KEY (vacancy_id, role_id)
);

-- 8. Индексы под аналитические запросы ---------------------------------------
CREATE INDEX idx_vacancies_employer   ON vacancies(employer_id);
CREATE INDEX idx_vacancies_experience ON vacancies(experience_id);
CREATE INDEX idx_vacancies_area       ON vacancies(area_id);
CREATE INDEX idx_vac_skills_skill     ON vacancy_skills(skill_id);
CREATE INDEX idx_vac_roles_role       ON vacancy_roles(role_id);
