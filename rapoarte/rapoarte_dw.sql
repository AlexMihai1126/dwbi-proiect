-- M2 / 10 - Rapoarte Data Warehouse (versiune de lucru)
-- Se executa in schema DW, dupa popularea tabelelor dimensionale si F_PLATI.
-- Granularitate: un rand din F_PLATI reprezinta o plata, nu o factura.
-- Incasarile reprezinta exclusiv plati cu status Confirmata.
-- Sunt acceptate atat etichetele ASCII din OLTP, cat si cele cu diacritice din M1.
-- Toate rapoartele sunt read-only; nu creeaza si nu modifica obiecte.

-- R1. Evolutia lunara a incasarilor confirmate
SELECT t.an,
       t.luna,
       t.luna_an,
       SUM(f.suma_plata) AS total_incasari,
       COUNT(*) AS nr_plati_confirmate
FROM f_plati f
JOIN dim_timp t ON t.id_timp = f.id_timp
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
WHERE s.denumire_status_plata IN ('Confirmata', 'Confirmată')
GROUP BY t.an, t.luna, t.luna_an
ORDER BY t.luna_an;

-- R2. Utilizarea metodelor de plata si rata de confirmare, pe tip de client
SELECT c.tip_client,
       m.denumire_metoda_plata AS metoda_plata,
       COUNT(*) AS nr_tranzactii,
       COUNT(CASE WHEN s.denumire_status_plata IN ('Confirmata', 'Confirmată')
                  THEN 1 END) AS nr_confirmate,
       ROUND(100 * COUNT(CASE WHEN s.denumire_status_plata IN ('Confirmata', 'Confirmată')
                             THEN 1 END) / COUNT(*), 2) AS rata_confirmare_pct,
       SUM(CASE WHEN s.denumire_status_plata IN ('Confirmata', 'Confirmată')
                THEN f.suma_plata ELSE 0 END) AS total_incasari
FROM f_plati f
JOIN dim_client c ON c.id_client = f.id_client
JOIN dim_metoda_plata m ON m.id_metoda_plata = f.id_metoda_plata
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
GROUP BY c.tip_client, m.denumire_metoda_plata
ORDER BY c.tip_client, nr_tranzactii DESC, metoda_plata;

-- R3. Incasari confirmate pe judet, regiune si total general (roll-up)
SELECT CASE WHEN GROUPING(l.regiune) = 1 THEN 'TOTAL GENERAL'
            ELSE l.regiune END AS regiune,
       CASE WHEN GROUPING(l.regiune) = 1 THEN NULL
            WHEN GROUPING(l.judet) = 1 THEN 'TOTAL REGIUNE'
            ELSE l.judet END AS judet,
       CASE WHEN GROUPING(l.regiune) = 1 THEN 'TOTAL_GENERAL'
            WHEN GROUPING(l.judet) = 1 THEN 'REGIUNE'
            ELSE 'JUDET' END AS nivel_agregare,
       SUM(f.suma_plata) AS total_incasari
FROM f_plati f
JOIN dim_locatie_proiect l ON l.id_locatie = f.id_locatie
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
WHERE s.denumire_status_plata IN ('Confirmata', 'Confirmată')
GROUP BY ROLLUP(l.regiune, l.judet)
ORDER BY GROUPING(l.regiune), l.regiune, GROUPING(l.judet), l.judet;

-- R4. Top 5 pachete dupa incasari confirmate pentru fiecare an
WITH incasari_pachete AS (
    SELECT t.an,
           p.id_pachet,
           p.denumire_pachet,
           SUM(f.suma_plata) AS total_incasari,
           COUNT(DISTINCT f.id_proiect) AS nr_proiecte
    FROM f_plati f
    JOIN dim_timp t ON t.id_timp = f.id_timp
    JOIN dim_pachet p ON p.id_pachet = f.id_pachet
    JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
    WHERE s.denumire_status_plata IN ('Confirmata', 'Confirmată')
    GROUP BY t.an, p.id_pachet, p.denumire_pachet
), clasament AS (
    SELECT i.*,
           ROW_NUMBER() OVER (
               PARTITION BY an
               ORDER BY total_incasari DESC, id_pachet
           ) AS pozitie
    FROM incasari_pachete i
)
SELECT an, pozitie, id_pachet, denumire_pachet,
       total_incasari, nr_proiecte
FROM clasament
WHERE pozitie <= 5
ORDER BY an, pozitie;

-- R5. Contributia gradelor de loialitate la incasarile fiecarui tip de client
WITH incasari_clienti AS (
    SELECT c.tip_client,
           c.grad_loialitate,
           COUNT(DISTINCT f.id_client) AS nr_clienti_platitori,
           COUNT(DISTINCT f.id_proiect) AS nr_proiecte,
           SUM(f.suma_plata) AS total_incasari
    FROM f_plati f
    JOIN dim_client c ON c.id_client = f.id_client
    JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
    WHERE s.denumire_status_plata IN ('Confirmata', 'Confirmată')
    GROUP BY c.tip_client, c.grad_loialitate
)
SELECT tip_client,
       grad_loialitate,
       nr_clienti_platitori,
       nr_proiecte,
       total_incasari,
       ROUND(total_incasari / NULLIF(nr_clienti_platitori, 0), 2)
           AS incasari_medii_per_client,
       ROUND(100 * total_incasari /
             NULLIF(SUM(total_incasari) OVER (PARTITION BY tip_client), 0), 2)
           AS pondere_incasari_pct
FROM incasari_clienti
ORDER BY tip_client,
         CASE grad_loialitate
             WHEN 'Standard' THEN 1
             WHEN 'Bronze' THEN 2
             WHEN 'Silver' THEN 3
             WHEN 'Gold' THEN 4
             WHEN 'Platinum' THEN 5
             ELSE 6
         END;
