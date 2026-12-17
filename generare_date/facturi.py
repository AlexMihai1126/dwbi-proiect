import random

from datetime import datetime, timedelta, time

import config

from db import inserare, validare_sau_inserare

PROB_FACTURI_STATUS_PROIECT = {
    "Finalizat": 0.99,
    "In editare": 0.95,
    "In desfasurare": 0.90,
    "Programat": 0.65,
    "Nou": 0.00,
    "Anulat": 0.30
}

PONDERI_STATUS_FACTURI = {
    "Finalizat": [1, 5, 10, 84],
    "In editare": [3, 7, 45, 45],
    "In desfasurare": [5, 15, 60, 20],
    "Programat": [10, 25, 55, 10]
}

PONDERI_MET_PLATA = {
    "PF": {
        "Card": 40,
        "Transfer bancar": 20,
        "Cash": 20,
        "Revolut": 18,
        "PayPal": 2
    },
    "PJ": {
        "Card": 10,
        "Transfer bancar": 80,
        "Cash": 5,
        "Revolut": 4,
        "PayPal": 1
    }
}


def generare_date_facturi(
        rng: random.Random,
        data_proiect: datetime,
        tip_client: str
) -> tuple[datetime, datetime]:
    data_referinta = min(
        data_proiect.date(),
        config.DATA_FINAL
    )

    zile_disponibile = (
            data_referinta - config.DATA_START
    ).days

    data_creare = data_referinta - timedelta(
        days=rng.randint(0, min(30, zile_disponibile))
    )

    data_creare_h = datetime.combine(
        data_creare,
        time(9, 0)
    )

    termen_plata = 14 if tip_client == "PF" else 30

    data_scadenta = data_creare_h + timedelta(
        days=termen_plata
    )

    return data_creare_h, data_scadenta


def alegere_status_factura(rng, status_proiect):
    if status_proiect == "Anulat":
        return "Anulata"

    return rng.choices(
        ["Emisa", "Trimisa", "Partial", "Platita"],
        weights=PONDERI_STATUS_FACTURI[status_proiect],
        k=1
    )[0]


def impartire_suma_in_plati(
        rng: random.Random,
        suma_total: int,
        nr: int
) -> list[int]:
    if suma_total <= 0 or nr <= 0:
        return []

    nr = min(nr, suma_total)

    if nr == 1:
        return [suma_total]

    puncte_delimitare = sorted(
        rng.sample(
            range(1, suma_total),
            nr - 1
        )
    )

    delimitari = [0] + puncte_delimitare + [suma_total]

    return [
        delimitari[i + 1] - delimitari[i]
        for i in range(len(delimitari) - 1)
    ]


def generare_data_plata(
        rng: random.Random,
        data_emitere: datetime,
        recenta: bool = False
) -> datetime:
    ref = config.DATA_FINAL

    if recenta:
        data_start = max(
            data_emitere.date(),
            ref - timedelta(days=7)
        )
        data_final = ref

    else:
        data_start = data_emitere.date()

        data_final = min(
            ref,
            data_start + timedelta(days=90)
        )

    zi_plata = data_start + timedelta(
        days=rng.randint(0, (data_final - data_start).days)
    )

    return datetime.combine(
        zi_plata,
        time(
            hour=rng.randint(10, 20),
            minute=rng.randint(0, 59)
        )
    )


def alege_metoda_plata(rng, tip_client):
    ponderi = PONDERI_MET_PLATA[tip_client]

    return rng.choices(
        list(ponderi.keys()),
        weights=list(ponderi.values()),
        k=1
    )[0]


def generare_plati(
        rng: random.Random,
        serie_factura: str,
        suma_total: int,
        status_factura: str,
        data_factura: datetime,
        tip_client: str,
        statusuri_plata: dict[str, int],
        metode_plata: dict[str, int]
) -> list[tuple]:
    if status_factura in ("Emisa", "Anulata"):
        return []

    tranzactii = []

    # calculeaza total platit
    if status_factura == "Platita":
        total_platit = suma_total

    elif status_factura == "Partial":
        total_platit = (
                suma_total * rng.randint(20, 80) // 100
        )

    else:
        total_platit = 0

    # genereaza plati
    if total_platit > 0:

        nr_plati = rng.choices(
            [1, 2, 3],
            weights=[25, 50, 25],
            k=1
        )[0]

        sume_plati = impartire_suma_in_plati(
            rng,
            total_platit,
            nr_plati
        )

        for suma in sume_plati:
            tranzactii.append((
                generare_data_plata(rng, data_factura),
                suma,
                "Confirmata",
                None
            ))

    # plati esuate
    if rng.random() < 0.18:
        suma = suma_total * rng.randint(20, 100) // 100

        tranzactii.append((
            generare_data_plata(rng, data_factura),
            suma,
            "Esuata",
            "Tranzactie esuata"
        ))

    # rambursari
    if rng.random() < 0.06:
        suma = suma_total * rng.randint(20, 100) // 100

        tranzactii.append((
            generare_data_plata(rng, data_factura),
            suma,
            "Rambursata",
            "Tranzactie rambursata"
        ))

    # in asteptare
    vechime_factura = (
            config.DATA_FINAL - data_factura.date()
    ).days

    ramas_plata = suma_total - total_platit

    if (
            ramas_plata > 0
            and vechime_factura <= 30
            and rng.random() < 0.35
    ):
        status = rng.choices(
            ["Initiata", "In asteptare"],
            weights=[30, 70],
            k=1
        )[0]

        tranzactii.append((
            generare_data_plata(
                rng,
                data_factura,
                recenta=True
            ),
            ramas_plata,
            status,
            None
        ))

    tranzactii.sort(key=lambda tr: tr[0])

    l_plati = []

    for idx, t in enumerate(
            tranzactii,
            start=1
    ):
        data_plata, suma, status, detalii = t

        metoda = alege_metoda_plata(
            rng,
            tip_client
        )

        ref_tranzactie = f"GEN-{serie_factura}-{idx:03d}"

        l_plati.append((
            serie_factura,
            data_plata,
            suma,
            metode_plata[metoda],
            ref_tranzactie,
            statusuri_plata[status],
            detalii
        ))

    return l_plati


def generare_facturi(conn):
    rng = random.Random(config.RNG_SEED)

    with conn.cursor() as cursor:

        cursor.execute("""
                       SELECT denumire_status_factura,
                              id_status_factura
                       FROM status_factura
                       """)

        status_facturi = dict(cursor.fetchall())

        cursor.execute("""
                       SELECT denumire_status_plata,
                              id_status_plata
                       FROM status_plata
                       """)

        status_plati = dict(cursor.fetchall())

        cursor.execute("""
                       SELECT denumire_metoda_plata,
                              id_metoda_plata
                       FROM metoda_plata
                       """)

        met_plata = dict(cursor.fetchall())

        cursor.execute("""
                       SELECT pm.id_proiect,
                              pm.data_proiect,
                              s.denumire_status_proiect,
                              c.tip_client,
                              CAST(
                                      (
                                          p.pret_baza +
                                          NVL(
                                                  SUM(
                                                          sp.cantitate *
                                                          sp.pret_aplicat
                                                  ),
                                                  0
                                          )
                                          ) * 100
                                  AS NUMBER (12, 0)
                              ) AS suma_totala
                       FROM proiect_media pm
                                JOIN pachet p
                                     ON pm.id_pachet = p.id_pachet
                                JOIN client c
                                     ON pm.id_client = c.id_client
                                JOIN status_proiect s
                                     ON pm.id_status_proiect = s.id_status_proiect
                                LEFT JOIN serviciu_proiect sp
                                          ON pm.id_proiect = sp.id_proiect
                       GROUP BY pm.id_proiect,
                                pm.data_proiect,
                                s.denumire_status_proiect,
                                c.tip_client,
                                p.pret_baza
                       ORDER BY pm.id_proiect
                       """)

        proiecte = cursor.fetchall()

    if not proiecte:
        raise ValueError("nu sunt proiecte")

    facturi_gen = []
    plati_gen = []

    for p in proiecte:

        (
            id_proiect,
            data_proiect,
            status_proiect,
            tip_client,
            suma_totala
        ) = p

        prob = PROB_FACTURI_STATUS_PROIECT[status_proiect]

        if rng.random() >= prob:
            continue

        suma_totala = int(suma_totala)

        data_emitere, data_scadenta = generare_date_facturi(
            rng,
            data_proiect,
            tip_client
        )

        status_factura = alegere_status_factura(
            rng,
            status_proiect
        )

        # serie generata cu 15 caractere
        serie = f"F{data_emitere.year}{id_proiect:010d}"

        facturi_gen.append((
            id_proiect,
            serie,
            data_emitere,
            data_scadenta,
            suma_totala,
            status_facturi[status_factura]
        ))

        plati_factura = generare_plati(
            rng,
            serie,
            suma_totala,
            status_factura,
            data_emitere,
            tip_client,
            status_plati,
            met_plata
        )

        plati_gen.extend(plati_factura)

    return facturi_gen, plati_gen, status_facturi


sql_select_facturi = """ \
                     SELECT id_proiect, \
                            serie, \
                            data_emitere, \
                            data_scadenta, \
                            CAST(total * 100 AS NUMBER (12, 0)), \
                            id_status_factura \
                     FROM factura \
                     """

sql_insert_facturi = """ \
                     INSERT INTO factura (id_proiect, \
                                          serie, \
                                          data_emitere, \
                                          data_scadenta, \
                                          total, \
                                          id_status_factura) \
                     VALUES (:1, :2, :3, :4, \
                             :5 / 100, \
                             :6) \
                     """

sql_select_plati = """ \
                   SELECT id_factura, \
                          data_plata, \
                          CAST(suma * 100 AS NUMBER (12, 0)), \
                          id_metoda_plata, \
                          referinta_tranzactie, \
                          id_status_plata, \
                          observatii \
                   FROM plata \
                   """

sql_insert_plati = """ \
                   INSERT INTO plata (id_factura, \
                                      data_plata, \
                                      suma, \
                                      id_metoda_plata, \
                                      referinta_tranzactie, \
                                      id_status_plata, \
                                      observatii) \
                   VALUES (:1, :2, \
                           :3 / 100, \
                           :4, :5, :6, :7) \
                   """


def inserare_date_facturare(conn):
    facturi, plati, status = generare_facturi(
        conn
    )

    with conn.cursor() as cursor:

        cursor.execute("SELECT COUNT(*) FROM factura")
        nr_facturi_db = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM plata")
        nr_plati_db = cursor.fetchone()[0]

    existent = nr_facturi_db > 0

    if existent:

        if (
                nr_facturi_db != len(facturi)
                or nr_plati_db != len(plati)
        ):
            raise ValueError(
                "Tabelul de facturi contine date.")

        validare_sau_inserare(
            conn,
            "factura",
            sql_select_facturi,
            sql_insert_facturi,
            facturi
        )

    else:

        if nr_plati_db:
            raise ValueError(
                "Tabelul de plati contine date."
            )

        l_facturi_initiale = []

        for f in facturi:

            status_final = f[5]

            if status_final in (
                    status["Platita"],
                    status["Partial"]
            ):
                status_initial = status["Trimisa"]

            else:
                status_initial = status_final

            l_facturi_initiale.append((
                *f[:5],
                status_initial
            ))

        inserare(
            conn,
            sql_insert_facturi,
            l_facturi_initiale,
            desc="FACTURA"
        )

    with conn.cursor() as cursor:

        cursor.execute("""
                       SELECT serie, id_factura
                       FROM factura
                       """)

        id_facturi = dict(cursor.fetchall())

    plati = [
        (
            id_facturi[p[0]],
            *p[1:]
        )
        for p in plati
    ]

    if existent:

        validare_sau_inserare(
            conn,
            "plata",
            sql_select_plati,
            sql_insert_plati,
            plati
        )

    else:

        inserare(
            conn,
            sql_insert_plati,
            plati,
            desc="PLATA"
        )

    # validare finalizare plati pe baza triggerilor
    status_asteptat_facturi = {
        f[1]: f[5]
        for f in facturi
    }

    with conn.cursor() as cursor:

        cursor.execute("""
                       SELECT serie, id_status_factura
                       FROM factura
                       """)

        statusuri_db = dict(cursor.fetchall())

    if statusuri_db != status_asteptat_facturi:
        l_facturi_eroare = [
            (
                serie,
                status_asteptat,
                statusuri_db.get(serie)
            )
            for serie, status_asteptat in status_asteptat_facturi.items()
            if statusuri_db.get(serie) != status_asteptat
        ]

        raise ValueError(
            f"Validare status facturi esuat: "
            f"{l_facturi_eroare[:10]}"
        )

    print(f"Facturi: {len(facturi)}")
    print(f"Plati: {len(plati)}")
    print("Validat statusuri din baza de date.")
