-- =====================================================================
-- 03_incarcare_initiala.sql  |  M2 - cerinta 4 (popularea initiala a DW)
-- Se ruleaza o singura data, ca DW_ADMIN, dupa 02_schema_dw.sql.
-- Ordinea conteaza: intai dimensiunile, apoi faptele
-- (cheile externe ENABLE NOVALIDATE verifica randurile noi).
-- =====================================================================

-- DIM_TIMP: o zi pe rand, 2020-01-01 .. 2027-12-31
-- (acopera platile generate si pe cele introduse din aplicatie in 2027)
INSERT INTO dim_timp (
    id_timp, data_calendaristica, zi, luna, nume_luna,
    luna_an, trimestru, trimestru_an, an
)
WITH zile AS (
    SELECT DATE '2020-01-01' + LEVEL - 1 AS dt
    FROM dual
    CONNECT BY LEVEL <= (DATE '2027-12-31' - DATE '2020-01-01' + 1)
)
SELECT TO_NUMBER(TO_CHAR(dt, 'YYYYMMDD')),
       dt,
       EXTRACT(DAY FROM dt),
       EXTRACT(MONTH FROM dt),
       TRIM(TO_CHAR(dt, 'Month', 'NLS_DATE_LANGUAGE = ROMANIAN')),
       TO_NUMBER(TO_CHAR(dt, 'YYYYMM')),
       TO_NUMBER(TO_CHAR(dt, 'Q')),
       TO_NUMBER(TO_CHAR(dt, 'YYYY') || TO_CHAR(dt, 'Q')),
       EXTRACT(YEAR FROM dt)
FROM zile;

INSERT INTO dim_client (id_client, nume, tip_client, grad_loialitate)
SELECT c.id_client, c.nume, c.tip_client, g.titlu_grad
FROM oltp_admin.client c
JOIN oltp_admin.grad_loialitate g ON g.id_grad = c.id_grad_loialitate;

INSERT INTO dim_pachet (
    id_pachet, denumire_pachet, pret_baza_curent, durata_min,
    nr_foto_incluse, nr_video_incluse, termen_livrare_zile, activ
)
SELECT id_pachet, denumire_pachet, pret_baza, durata_min,
       nr_foto_incluse, nr_video_incluse, termen_livrare_zile, NVL(activ, FALSE)
FROM oltp_admin.pachet;

INSERT INTO dim_proiect (id_proiect, data_proiect, data_livrare, status_proiect)
SELECT pm.id_proiect, pm.data_proiect, pm.data_livrare, sp.denumire_status_proiect
FROM oltp_admin.proiect_media pm
JOIN oltp_admin.status_proiect sp ON sp.id_status_proiect = pm.id_status_proiect;

INSERT INTO dim_metoda_plata (id_metoda_plata, denumire_metoda_plata)
SELECT id_metoda_plata, denumire_metoda_plata
FROM oltp_admin.metoda_plata;

INSERT INTO dim_status_plata (id_status_plata, denumire_status_plata)
SELECT id_status_plata, denumire_status_plata
FROM oltp_admin.status_plata;

-- Inregistrarea speciala pentru proiectele fara locatie
INSERT INTO dim_locatie_proiect (
    id_locatie, id_oras, id_judet, denumire_locatie, adresa,
    oras, judet, regiune, tara
)
VALUES (0, 0, 0, 'Necunoscut', 'Necunoscut',
        'Necunoscut', 'Necunoscut', 'Necunoscut', 'Romania');

INSERT INTO dim_locatie_proiect (
    id_locatie, id_oras, id_judet, denumire_locatie, adresa,
    oras, judet, regiune, tara
)
SELECT l.id_locatie,
       o.id_oras,
       j.id_judet,
       NVL(l.denumire_locatie, 'Necunoscut'),
       NVL(l.adresa, 'Necunoscut'),
       o.denumire_oras,
       j.denumire_judet,
       regiune_judet(j.denumire_judet),
       'Romania'
FROM oltp_admin.locatie l
JOIN oltp_admin.oras o  ON o.id_oras = l.id_oras
JOIN oltp_admin.judet j ON j.id_judet = o.id_judet;

-- Faptele: un rand pentru fiecare plata din OLTP
INSERT INTO f_plati (
    id_plata, serie_factura, id_timp, id_client, id_pachet,
    id_proiect, id_metoda_plata, id_status_plata, id_locatie, suma_plata
)
SELECT p.id_plata,
       f.serie,
       TO_NUMBER(TO_CHAR(p.data_plata, 'YYYYMMDD')),
       pm.id_client,
       pm.id_pachet,
       f.id_proiect,
       p.id_metoda_plata,
       p.id_status_plata,
       NVL(pm.id_locatie, 0),
       p.suma
FROM oltp_admin.plata p
JOIN oltp_admin.factura f        ON f.id_factura = p.id_factura
JOIN oltp_admin.proiect_media pm ON pm.id_proiect = f.id_proiect;

COMMIT;

BEGIN
    DBMS_STATS.GATHER_SCHEMA_STATS(ownname => USER, cascade => TRUE);
END;
/

-- ---------------------------------------------------------------------
-- Verificari (capturi pentru cerinta 4)
-- ---------------------------------------------------------------------

-- 1. Numar de randuri: F_PLATI trebuie sa aiba exact cate plati are OLTP
SELECT 'DIM_TIMP' AS tabel, COUNT(*) AS nr FROM dim_timp UNION ALL
SELECT 'DIM_CLIENT', COUNT(*) FROM dim_client UNION ALL
SELECT 'DIM_PACHET', COUNT(*) FROM dim_pachet UNION ALL
SELECT 'DIM_PROIECT', COUNT(*) FROM dim_proiect UNION ALL
SELECT 'DIM_METODA_PLATA', COUNT(*) FROM dim_metoda_plata UNION ALL
SELECT 'DIM_STATUS_PLATA', COUNT(*) FROM dim_status_plata UNION ALL
SELECT 'DIM_LOCATIE_PROIECT', COUNT(*) FROM dim_locatie_proiect UNION ALL
SELECT 'F_PLATI', COUNT(*) FROM f_plati UNION ALL
SELECT 'OLTP: PLATA', COUNT(*) FROM oltp_admin.plata;

-- 2. Regiuni: "Necunoscut" trebuie sa aiba exact 1 rand (cel cu ID 0).
--    Daca are mai multe, numele unor judete nu au fost recunoscute.
SELECT regiune, tara, COUNT(*) AS nr_locatii
FROM dim_locatie_proiect
GROUP BY regiune, tara
ORDER BY regiune;

-- 3. Totalul incasat trebuie sa fie identic in OLTP si DW
SELECT (SELECT SUM(suma) FROM oltp_admin.plata) AS total_oltp,
       (SELECT SUM(suma_plata) FROM f_plati)    AS total_dw
FROM dual;
