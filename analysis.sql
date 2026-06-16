-- analysis.sql — Этап 4: аналитические запросы к БД hh_analytics (все ИТ-вакансии).
-- Запуск:  psql -U postgres -d hh_analytics -f analysis.sql

-- 1. Самые востребованные ИТ-роли (COUNT + JOIN + GROUP BY).
SELECT pr.name AS role,
       COUNT(vr.vacancy_id) AS vacancies_cnt
FROM professional_roles pr
JOIN vacancy_roles vr ON vr.role_id = pr.role_id
GROUP BY pr.name
ORDER BY vacancies_cnt DESC
LIMIT 15;

-- 2. Средняя НАЧАЛЬНАЯ зарплата (salary_min, KZT) по ИТ-роли.
--    Берём только роли с указанной зарплатой минимум в 5 вакансиях.
SELECT pr.name AS role,
       COUNT(*) FILTER (WHERE v.salary_min IS NOT NULL) AS with_salary,
       ROUND(AVG(v.salary_min)) AS avg_start_salary_kzt
FROM professional_roles pr
JOIN vacancy_roles vr ON vr.role_id = pr.role_id
JOIN vacancies v      ON v.vacancy_id = vr.vacancy_id
GROUP BY pr.name
HAVING COUNT(*) FILTER (WHERE v.salary_min IS NOT NULL) >= 5
ORDER BY avg_start_salary_kzt DESC NULLS LAST;

-- 3. Топ-10 навыков по всем ИТ-вакансиям (COUNT + JOIN + GROUP BY).
SELECT s.skill_name,
       COUNT(vs.vacancy_id) AS vacancies_cnt
FROM skills s
JOIN vacancy_skills vs ON vs.skill_id = s.skill_id
GROUP BY s.skill_name
ORDER BY vacancies_cnt DESC
LIMIT 10;

-- 4. Средняя зарплата (KZT) в разрезе требуемого опыта.
SELECT e.name                   AS experience,
       COUNT(v.vacancy_id)      AS vacancies_cnt,
       ROUND(AVG(v.salary_avg)) AS avg_salary_kzt
FROM vacancies v
JOIN experience_levels e ON e.experience_id = v.experience_id
WHERE v.salary_avg IS NOT NULL
GROUP BY e.name
ORDER BY avg_salary_kzt DESC;

-- 5. Города с наибольшим числом ИТ-вакансий.
SELECT a.name     AS city,
       COUNT(*)   AS vacancies_cnt
FROM vacancies v
JOIN areas a ON a.area_id = v.area_id
GROUP BY a.name
ORDER BY vacancies_cnt DESC
LIMIT 10;

-- 6. Работодатели с наибольшим числом открытых ИТ-вакансий.
SELECT emp.name AS employer,
       COUNT(*) AS open_vacancies
FROM vacancies v
JOIN employers emp ON emp.employer_id = v.employer_id
GROUP BY emp.name
ORDER BY open_vacancies DESC
LIMIT 10;

-- 7. Доля вакансий с указанной зарплатой, %.
SELECT ROUND(100.0 * COUNT(salary_avg) / COUNT(*), 1) AS pct_with_salary
FROM vacancies;

-- 8. Топ навыков внутри роли «Программист, разработчик» (id 96).
SELECT s.skill_name,
       COUNT(*) AS cnt
FROM vacancy_roles vr
JOIN vacancy_skills vs ON vs.vacancy_id = vr.vacancy_id
JOIN skills s          ON s.skill_id = vs.skill_id
WHERE vr.role_id = 96
GROUP BY s.skill_name
ORDER BY cnt DESC
LIMIT 10;
