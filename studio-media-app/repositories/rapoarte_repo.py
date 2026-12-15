"""Cererile M2.10 din dwbi-proiect/rapoarte/rapoarte_dw.sql, commit ccf9596.

Filtrele opționale se aplică pe F_PLATI înainte de agregare și clasare.
Valorile utilizatorului sunt transmise exclusiv prin variabile bind.
"""

CERERI = {
    "luni": """
SELECT t.an,
       t.luna,
       t.luna_an,
       SUM(f.suma_plata) AS total_incasari,
       COUNT(*) AS nr_plati_confirmate
FROM {sursa} f
JOIN dim_timp t ON t.id_timp = f.id_timp
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
WHERE s.denumire_status_plata IN ('Confirmata', 'Confirmată')
GROUP BY t.an, t.luna, t.luna_an
ORDER BY t.luna_an
""",
    "metode": """
SELECT c.tip_client,
       m.denumire_metoda_plata AS metoda_plata,
       COUNT(*) AS nr_tranzactii,
       COUNT(CASE WHEN s.denumire_status_plata IN ('Confirmata', 'Confirmată')
                  THEN 1 END) AS nr_confirmate,
       ROUND(100 * COUNT(CASE WHEN s.denumire_status_plata IN ('Confirmata', 'Confirmată')
                             THEN 1 END) / COUNT(*), 2) AS rata_confirmare_pct,
       SUM(CASE WHEN s.denumire_status_plata IN ('Confirmata', 'Confirmată')
                THEN f.suma_plata ELSE 0 END) AS total_incasari
FROM {sursa} f
JOIN dim_client c ON c.id_client = f.id_client
JOIN dim_metoda_plata m ON m.id_metoda_plata = f.id_metoda_plata
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
GROUP BY c.tip_client, m.denumire_metoda_plata
ORDER BY c.tip_client, nr_tranzactii DESC, metoda_plata
""",
    "geografie": """
SELECT CASE WHEN GROUPING(l.regiune) = 1 THEN 'TOTAL GENERAL'
            ELSE l.regiune END AS regiune,
       CASE WHEN GROUPING(l.regiune) = 1 THEN NULL
            WHEN GROUPING(l.judet) = 1 THEN 'TOTAL REGIUNE'
            ELSE l.judet END AS judet,
       CASE WHEN GROUPING(l.regiune) = 1 THEN 'TOTAL_GENERAL'
            WHEN GROUPING(l.judet) = 1 THEN 'REGIUNE'
            ELSE 'JUDET' END AS nivel_agregare,
       SUM(f.suma_plata) AS total_incasari
FROM {sursa} f
JOIN dim_locatie_proiect l ON l.id_locatie = f.id_locatie
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
WHERE s.denumire_status_plata IN ('Confirmata', 'Confirmată')
GROUP BY ROLLUP(l.regiune, l.judet)
ORDER BY GROUPING(l.regiune), l.regiune, GROUPING(l.judet), l.judet
""",
    "pachete": """
WITH incasari_pachete AS (
    SELECT t.an,
           p.id_pachet,
           p.denumire_pachet,
           SUM(f.suma_plata) AS total_incasari,
           COUNT(DISTINCT f.id_proiect) AS nr_proiecte
    FROM {sursa} f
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
ORDER BY an, pozitie
""",
    "loialitate": """
WITH incasari_clienti AS (
    SELECT c.tip_client,
           c.grad_loialitate,
           COUNT(DISTINCT f.id_client) AS nr_clienti_platitori,
           COUNT(DISTINCT f.id_proiect) AS nr_proiecte,
           SUM(f.suma_plata) AS total_incasari
    FROM {sursa} f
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
         END
""",
}


def optiuni(cur):
    cur.execute("""
        SELECT DISTINCT TRUNC(id_timp / 10000) AS an
        FROM f_plati ORDER BY an DESC
    """)
    ani = [int(an) for an, in cur]
    cur.execute("SELECT DISTINCT regiune FROM dim_locatie_proiect ORDER BY regiune")
    return ani, [nume for nume, in cur]


def randuri(cur, raport, inceput=None, sfarsit=None, regiune="", compara=False):
    conditii, parametri = [], {}
    if inceput is not None:
        interval = "(id_timp >= :inceput AND id_timp < :sfarsit)"
        parametri.update(inceput=inceput, sfarsit=sfarsit)
        if compara:
            interval += " OR (id_timp >= :start_anterior AND id_timp < :stop_anterior)"
            parametri.update(start_anterior=inceput - 10000, stop_anterior=sfarsit - 10000)
        conditii.append(f"({interval})")
    if regiune:
        conditii.append("id_locatie IN (SELECT id_locatie FROM dim_locatie_proiect WHERE regiune = :regiune)")
        parametri["regiune"] = regiune
    sursa = "f_plati"
    if conditii:
        sursa = "(SELECT * FROM f_plati WHERE " + " AND ".join(conditii) + ")"
    cur.execute(CERERI[raport].format(sursa=sursa), parametri)
    chei = [col[0].lower() for col in cur.description]
    return [dict(zip(chei, valori)) for valori in cur]
