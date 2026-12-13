-- =====================================================================
-- 08_partitii.sql  |  M2 - cerinta 8 (partitii + cerere cu plan de executie)
-- Se ruleaza ca DW_ADMIN. Partitiile sunt definite in 02_schema_dw.sql.
-- =====================================================================

-- 1. Distributia randurilor pe partitii (statistici colectate la incarcare)
SELECT table_name, partition_name, high_value, num_rows
FROM user_tab_partitions
WHERE table_name IN ('F_PLATI', 'DIM_LOCATIE_PROIECT')
ORDER BY table_name, partition_position;

-- 2. Cererea: "Sa se afiseze totalul incasarilor din trimestrul 4 al anului 2026
--             pentru proiectele din regiunea Nord-Est, pentru fiecare metoda de plata."
SELECT mp.denumire_metoda_plata,
       COUNT(*)          AS nr_plati,
       SUM(f.suma_plata) AS total_incasari
FROM f_plati f
JOIN dim_locatie_proiect lp ON lp.id_locatie = f.id_locatie
JOIN dim_metoda_plata mp    ON mp.id_metoda_plata = f.id_metoda_plata
WHERE f.id_timp >= 20261001
  AND f.id_timp <  20270101
  AND lp.regiune = 'Nord-Est'
GROUP BY mp.denumire_metoda_plata
ORDER BY total_incasari DESC;

-- 3. Planul de executie
EXPLAIN PLAN SET STATEMENT_ID = 'DEMO_PART_T4_2026_NE' FOR
SELECT mp.denumire_metoda_plata,
       COUNT(*)          AS nr_plati,
       SUM(f.suma_plata) AS total_incasari
FROM f_plati f
JOIN dim_locatie_proiect lp ON lp.id_locatie = f.id_locatie
JOIN dim_metoda_plata mp    ON mp.id_metoda_plata = f.id_metoda_plata
WHERE f.id_timp >= 20261001
  AND f.id_timp <  20270101
  AND lp.regiune = 'Nord-Est'
GROUP BY mp.denumire_metoda_plata
ORDER BY total_incasari DESC;

SELECT *
FROM TABLE(DBMS_XPLAN.DISPLAY(
    statement_id => 'DEMO_PART_T4_2026_NE',
    format       => 'BASIC +PARTITION +COST +PREDICATE'
));

-- Ce trebuie sa apara in plan:
--   PARTITION RANGE SINGLE pe F_PLATI, cu Pstart = Pstop (partitia p_2026_t4)
--   PARTITION LIST SINGLE pe DIM_LOCATIE_PROIECT (partitia p_nord_est)
-- adica fiecare tabel este citit dintr-o singura partitie.