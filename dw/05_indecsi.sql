-- =====================================================================
-- 05_indecsi.sql  |  M2 - cerinta 6 (indecsi + cerere cu plan de executie)
-- Se ruleaza ca DW_ADMIN.
--
-- IDX_PLATI_METODA     - bitmap pe cheia externa ID_METODA_PLATA din F_PLATI
-- IDX_PLATI_TIP_CLIENT - bitmap join pe F_PLATI dupa DIM_CLIENT.TIP_CLIENT
-- Ambii sunt LOCAL, pentru ca F_PLATI este partitionat.
-- =====================================================================
DROP INDEX IF EXISTS idx_plati_metoda;
DROP INDEX IF EXISTS idx_plati_tip_client;

CREATE BITMAP INDEX idx_plati_metoda
ON f_plati (id_metoda_plata)
LOCAL;

CREATE BITMAP INDEX idx_plati_tip_client
ON f_plati (dim_client.tip_client)
FROM f_plati, dim_client
WHERE f_plati.id_client = dim_client.id_client
LOCAL;

BEGIN
    DBMS_STATS.GATHER_SCHEMA_STATS(ownname => USER, cascade => TRUE);
    -- histograma pe metoda de plata: optimizatorul afla ca PayPal este rar (~1,7%)
    DBMS_STATS.GATHER_TABLE_STATS(
        ownname    => USER,
        tabname    => 'F_PLATI',
        method_opt => 'FOR COLUMNS ID_METODA_PLATA SIZE 254',
        cascade    => TRUE
    );
END;
/

-- Indecsii creati (captura)
SELECT index_name, table_name, index_type, partitioned, join_index
FROM user_indexes
WHERE index_name IN ('IDX_PLATI_METODA', 'IDX_PLATI_TIP_CLIENT');

-- Distributia platilor pe metode (justifica alegerea metodei PayPal)
SELECT m.id_metoda_plata, m.denumire_metoda_plata, COUNT(*) AS nr_plati,
       ROUND(100 * RATIO_TO_REPORT(COUNT(*)) OVER (), 2) AS procent
FROM f_plati f
JOIN dim_metoda_plata m ON m.id_metoda_plata = f.id_metoda_plata
GROUP BY m.id_metoda_plata, m.denumire_metoda_plata
ORDER BY nr_plati;

-- ---------------------------------------------------------------------
-- Cererea: "Cate plati au efectuat clientii persoane juridice
--           prin PayPal in anul 2026?"
-- Conditia pe timp este scrisa exact pe limitele partitiilor
-- (>= 20260101 AND < 20270101), astfel incat partition pruning o acopera.
-- ---------------------------------------------------------------------
SELECT COUNT(*) AS nr_plati
FROM f_plati f
JOIN dim_client c ON c.id_client = f.id_client
WHERE c.tip_client = 'PJ'
  AND f.id_metoda_plata = 5          -- 5 = PayPal
  AND f.id_timp >= 20260101 AND f.id_timp < 20270101;

EXPLAIN PLAN SET STATEMENT_ID = 'PLAN_INDECSI' FOR
SELECT COUNT(*) AS nr_plati
FROM f_plati f
JOIN dim_client c ON c.id_client = f.id_client
WHERE c.tip_client = 'PJ'
  AND f.id_metoda_plata = 5
  AND f.id_timp >= 20260101 AND f.id_timp < 20270101;

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(statement_id => 'PLAN_INDECSI'));

-- Planul obtinut (fara hint):
--   PARTITION RANGE ITERATOR (25-28)
--     TABLE ACCESS BY LOCAL INDEX ROWID BATCHED  F_PLATI
--       BITMAP CONVERSION TO ROWIDS
--         BITMAP AND
--           BITMAP INDEX SINGLE VALUE  IDX_PLATI_METODA
--           BITMAP INDEX SINGLE VALUE  IDX_PLATI_TIP_CLIENT
-- Cost 259, fata de 1161 pentru scanarea completa a partitiilor.
-- DIM_CLIENT nu mai apare: indexul bitmap join elimina join-ul.

-- ---------------------------------------------------------------------
-- Comparatie (optional): aceeasi cerere pentru Cash (16% din plati).
-- Optimizatorul alege scanarea completa, pentru ca presupune ca filtrele
-- PJ si Cash sunt independente si supraestimeaza rezultatul
-- (~16.000 de randuri estimate, ~2.300 reale).
-- ---------------------------------------------------------------------
EXPLAIN PLAN SET STATEMENT_ID = 'PLAN_COMPARATIE' FOR
SELECT COUNT(*) AS nr_plati
FROM f_plati f
JOIN dim_client c ON c.id_client = f.id_client
WHERE c.tip_client = 'PJ'
  AND f.id_metoda_plata = 3          -- 3 = Cash
  AND f.id_timp >= 20260101 AND f.id_timp < 20270101;

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(statement_id => 'PLAN_COMPARATIE'));