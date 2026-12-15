-- =====================================================================
-- 09_optimizare.sql  |  M2 - cerinta 9 (optimizarea cererii din M1.9)
-- Se ruleaza ca DW_ADMIN dupa incarcarea depozitului.
-- =====================================================================

-- Cererea din M1.9, comuna punctelor a si b.
-- Primele trei pachete dupa incasari in fiecare regiune si trimestru.
-- Ponderea se calculeaza inainte de alegerea primelor trei pachete.
CREATE OR REPLACE VIEW v_m29_top_pachete AS
WITH totaluri AS (
    SELECT t.an, t.trimestru, l.regiune, f.id_pachet,
           SUM(f.suma_plata) AS incasari
    FROM f_plati f
    JOIN dim_timp t ON t.id_timp = f.id_timp
    JOIN dim_locatie_proiect l ON l.id_locatie = f.id_locatie
    WHERE f.id_timp >= 20260101 AND f.id_timp < 20270101
      AND f.id_status_plata = 3 AND f.id_locatie <> 0
    GROUP BY t.an, t.trimestru, l.regiune, f.id_pachet
), clasament AS (
    SELECT an, trimestru, regiune, id_pachet, incasari,
           ROW_NUMBER() OVER (
               PARTITION BY an, trimestru, regiune
               ORDER BY incasari DESC, id_pachet
           ) AS pozitie,
           ROUND(100 * RATIO_TO_REPORT(incasari) OVER (
               PARTITION BY an, trimestru, regiune
           ), 2) AS pondere_pct
    FROM totaluri
)
SELECT c.regiune, c.trimestru, c.pozitie, p.denumire_pachet,
       c.incasari, c.pondere_pct
FROM clasament c
JOIN dim_pachet p ON p.id_pachet = c.id_pachet
WHERE c.pozitie <= 3;

-- a. Planul de executie ales de optimizatorul bazat pe cost
-- Fara rescriere, Oracle grupeaza platile din F_PLATI (HASH GROUP BY).
ALTER SESSION SET QUERY_REWRITE_ENABLED = FALSE;

EXPLAIN PLAN SET STATEMENT_ID = 'M29_INITIAL' FOR
SELECT * FROM v_m29_top_pachete
ORDER BY regiune, trimestru, pozitie;

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(
    'PLAN_TABLE', 'M29_INITIAL',
    'BASIC +ROWS +COST +PARTITION +PREDICATE'));

-- Rezultatul cererii inainte de optimizare.
SELECT * FROM v_m29_top_pachete
ORDER BY regiune, trimestru, pozitie;

-- b. Optimizarea cererii si planul de executie obtinut
-- Pastram totalurile pe trimestre, regiuni si pachete intr-o vizualizare materializata.
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_m29_incasari_2026
BUILD DEFERRED
REFRESH COMPLETE ON DEMAND
ENABLE QUERY REWRITE
AS
SELECT t.an, t.trimestru, l.regiune, f.id_pachet,
       SUM(f.suma_plata) AS incasari
FROM f_plati f
JOIN dim_timp t ON t.id_timp = f.id_timp
JOIN dim_locatie_proiect l ON l.id_locatie = f.id_locatie
WHERE f.id_timp >= 20260101 AND f.id_timp < 20270101
  AND f.id_status_plata = 3 AND f.id_locatie <> 0
GROUP BY t.an, t.trimestru, l.regiune, f.id_pachet;

EXECUTE DBMS_MVIEW.REFRESH('MV_M29_INCASARI_2026', 'C');
EXECUTE DBMS_STATS.GATHER_TABLE_STATS(USER, 'MV_M29_INCASARI_2026');

-- Activam rescrierea si verificam daca in plan apare MAT_VIEW REWRITE ACCESS FULL.
ALTER SESSION SET QUERY_REWRITE_ENABLED = TRUE;

EXPLAIN PLAN SET STATEMENT_ID = 'M29_OPTIMIZAT' FOR
SELECT * FROM v_m29_top_pachete
ORDER BY regiune, trimestru, pozitie;

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(
    'PLAN_TABLE', 'M29_OPTIMIZAT',
    'BASIC +ROWS +COST +PARTITION +PREDICATE'));

-- Rezultatul cererii dupa optimizare.
SELECT * FROM v_m29_top_pachete
ORDER BY regiune, trimestru, pozitie;
