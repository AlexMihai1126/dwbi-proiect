SELECT s.denumire_status_proiect,
       COUNT(p.id_proiect) AS nr_proiecte
FROM status_proiect s
LEFT JOIN proiect_media p
    ON p.id_status_proiect = s.id_status_proiect
GROUP BY s.denumire_status_proiect
ORDER BY nr_proiecte DESC;


SELECT g.titlu_grad,
       COUNT(DISTINCT c.id_client) AS nr_clienti,
       COUNT(p.id_proiect) AS nr_proiecte,
       ROUND(
           COUNT(p.id_proiect) /
           NULLIF(COUNT(DISTINCT c.id_client), 0),
           2
       ) AS proiecte_per_client
FROM grad_loialitate g
LEFT JOIN client c
    ON c.id_grad_loialitate = g.id_grad
LEFT JOIN proiect_media p
    ON p.id_client = c.id_client
GROUP BY g.id_grad, g.titlu_grad
ORDER BY g.id_grad;


SELECT pm.id_proiect,
       p.denumire_pachet,
       p.pret_baza,
       NVL(SUM(sp.cantitate * sp.pret_aplicat), 0)
           AS total_servicii,
       p.pret_baza +
       NVL(SUM(sp.cantitate * sp.pret_aplicat), 0)
           AS total_proiect
FROM proiect_media pm
JOIN pachet p
    ON p.id_pachet = pm.id_pachet
LEFT JOIN serviciu_proiect sp
    ON sp.id_proiect = pm.id_proiect
GROUP BY pm.id_proiect,
         p.denumire_pachet,
         p.pret_baza
ORDER BY pm.id_proiect;


SELECT s.denumire_status_factura,
       COUNT(f.id_factura) AS nr_facturi,
       SUM(f.total) AS valoare_totala
FROM status_factura s
LEFT JOIN factura f
    ON f.id_status_factura = s.id_status_factura
GROUP BY s.id_status_factura,
         s.denumire_status_factura
ORDER BY s.id_status_factura;



SELECT s.denumire_status_plata,
       COUNT(p.id_plata) AS nr_plati,
       SUM(p.suma) AS suma_totala
FROM status_plata s
LEFT JOIN plata p
    ON p.id_status_plata = s.id_status_plata
GROUP BY s.id_status_plata,
         s.denumire_status_plata
ORDER BY s.id_status_plata;


SELECT m.denumire_metoda_plata,
       COUNT(p.id_plata) AS nr_plati,
       SUM(p.suma) AS suma_incasata
FROM plata p
JOIN metoda_plata m
    ON p.id_metoda_plata = m.id_metoda_plata
JOIN status_plata s
    ON p.id_status_plata = s.id_status_plata
WHERE s.denumire_status_plata = 'Confirmata'
GROUP BY m.denumire_metoda_plata
ORDER BY suma_incasata DESC;


SELECT f.id_factura,
       f.serie,
       f.total,
       SUM(p.suma) AS total_achitat
FROM factura f
JOIN plata p
    ON f.id_factura = p.id_factura
JOIN status_plata s
    ON p.id_status_plata = s.id_status_plata
WHERE s.denumire_status_plata = 'Confirmata'
GROUP BY f.id_factura,
         f.serie,
         f.total
HAVING SUM(p.suma) > f.total;


WITH incasari AS (
    SELECT f.id_factura,
           f.serie,
           f.total,
           sf.denumire_status_factura AS status_factura,
           NVL(
               SUM(
                   CASE
                       WHEN sp.denumire_status_plata = 'Confirmata'
                       THEN p.suma
                       ELSE 0
                   END
               ),
               0
           ) AS total_achitat
    FROM factura f
    JOIN status_factura sf
        ON f.id_status_factura = sf.id_status_factura
    LEFT JOIN plata p
        ON f.id_factura = p.id_factura
    LEFT JOIN status_plata sp
        ON p.id_status_plata = sp.id_status_plata
    GROUP BY f.id_factura,
             f.serie,
             f.total,
             sf.denumire_status_factura
)
SELECT *
FROM incasari
WHERE
    (status_factura = 'Platita'
        AND total_achitat <> total)
    OR
    (status_factura = 'Partial'
        AND (total_achitat <= 0 OR total_achitat >= total))
    OR
    (status_factura IN ('Emisa', 'Trimisa', 'Anulata')
        AND total_achitat <> 0);



SELECT p.id_plata,
       f.serie,
       f.data_emitere,
       p.data_plata
FROM plata p
JOIN factura f
    ON p.id_factura = f.id_factura
WHERE p.data_plata < f.data_emitere;

SELECT tablespace_name,
       ROUND(bytes / 1024 / 1024, 2) AS used_mb,
       CASE
           WHEN max_bytes = -1 THEN 'UNLIMITED'
           ELSE TO_CHAR(
               ROUND(max_bytes / 1024 / 1024, 2)
           )
       END AS quota_mb
FROM user_ts_quotas;