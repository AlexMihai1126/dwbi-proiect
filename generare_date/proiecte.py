import random
import re

from calendar import monthrange
from datetime import datetime, timedelta, time
from itertools import accumulate

import config

from db import validare_sau_inserare

PROB_ACTIVITATE_CLIENT = {
    "Standard": 1,
    "Bronze": 2,
    "Silver": 4,
    "Gold": 7,
    "Platinum": 12
}

PONDERI_LUNI = [
    4, 5, 6, 7, 10, 11,
    12, 12, 11, 8, 6, 8
]

PROB_STATUS_PROIECT = {
    "Nou": 2,
    "Programat": 3,
    "In desfasurare": 1,
    "In editare": 2,
    "Finalizat": 84,
    "Anulat": 8
}

PACHETE_PF = {
    "Basic Foto",
    "Standard Foto",
    "Foto + Video",
    "Portret Individual",
    "Sedinta Foto Familie",
    "Nunta Foto",
    "Nunta Foto + Video",
    "Botez Foto + Video",
    "Cununie Civila",
    "Absolvire",
    "Fotografie Auto"
}

PACHETE_PJ = {
    "Eveniment Corporate",
    "Reclama Social Media",
    "Portrete Corporate",
    "Fotografie Produs",
    "Fotografie Imobiliara",
    "Fotografie Auto",
    "Eveniment Motorsport",
    "Social Media Reels",
    "Interviu Video"
}

SERVICII_FOTO = {
    "Foto retouch extra",
    "Retus avansat portret",
    "Editare foto premium",
    "Album foto premium",
    "Print foto 20x30",
    "Selectie foto preview",
    "Fotograf suplimentar",
    "Livrare fisiere RAW"
}

SERVICII_VIDEO = {
    "Video extra",
    "Unghi suplimentar video",
    "Clip vertical",
    "Teaser video",
    "Subtitrare video",
    "Muzica licentiata",
    "Filmari cu drona",
    "Videograf suplimentar",
    "Color grading cinematic",
    "Editare audio profesionala",
    "Timelapse"
}


def generare_distributie_date():
    start = config.DATA_START
    final = config.DATA_FINAL - timedelta(days=1)

    date = []
    ponderi = []

    curent = start

    while curent <= final:
        date.append(curent)

        zile_luna = monthrange(
            curent.year,
            curent.month
        )[1]

        ponderi.append(
            PONDERI_LUNI[curent.month - 1]
            / zile_luna
        )

        curent += timedelta(days=1)

    return date, list(accumulate(ponderi))


def generare_ora_proiect(rng, zi):
    return datetime.combine(
        zi,
        time(
            hour=rng.randint(9, 18),
            minute=rng.choice([0, 15, 30, 45])
        )
    )


def generare_data_proiect(rng, status_proiect, data_proiect, prob_data):
    ref = config.DATA_FINAL

    if status_proiect == "Nou":
        return None

    if status_proiect == "Programat":
        zi = ref + timedelta(
            days=rng.randint(1, 60)
        )

    elif status_proiect == "In desfasurare":
        zi = ref

    elif status_proiect == "In editare":
        zi = ref - timedelta(
            days=rng.randint(1, 14)
        )

    else:
        zi = rng.choices(
            data_proiect,
            cum_weights=prob_data,
            k=1
        )[0]

    return generare_ora_proiect(rng, zi)


def generare_data_livrare(
        rng: random.Random,
        status_proiect: str,
        data_proiect: datetime | None,
        termen_livrare: int
) -> datetime | None:
    if status_proiect != "Finalizat":
        return None

    if data_proiect is None:
        raise ValueError(
            "Un proiect finalizat trebuie sa aiba o data."
        )

    zile_disponibile = (
            config.DATA_FINAL - data_proiect.date()
    ).days

    zile_livrare = rng.randint(
        0,
        min(termen_livrare, zile_disponibile)
    )

    return data_proiect + timedelta(
        days=zile_livrare
    )


def selectare_pachet(
        rng: random.Random,
        pachete: list[tuple],
        tip_client: str,
        data_proiect: datetime | None
) -> tuple:
    pachete_dispobibile = (
        PACHETE_PF
        if tip_client == "PF"
        else PACHETE_PJ
    )

    l_pachete = []
    prob = []

    for p in pachete:

        id_pachet, nume, nr_poze, nr_video, termen_livrare, activ = p

        if not activ:

            proiect_craciun = (
                    nume == "Portret Cuplu Craciun"
                    and data_proiect is not None
                    and data_proiect.month == 12
                    and data_proiect.year < config.DATA_FINAL.year
            )

            if not proiect_craciun:
                continue

        l_pachete.append(p)

        if nume == "Portret Cuplu Craciun":
            prob.append(8 if tip_client == "PF" else 1)
        else:
            prob.append(6 if nume in pachete_dispobibile else 1)

    return rng.choices(
        l_pachete,
        weights=prob,
        k=1
    )[0]


LOCATII_PACHET = {
    "Nunta Foto": ["Event Hall", "Hotel", "Garden"],
    "Nunta Foto + Video": ["Event Hall", "Hotel", "Garden"],
    "Botez Foto + Video": ["Event Hall", "Restaurant", "Hotel"],
    "Eveniment Corporate": ["Conference Center", "Hotel", "Business Center"],
    "Portrete Corporate": ["Studio", "Business Center"],
    "Fotografie Produs": ["Studio", "Business Center"],
    "Portret Individual": ["Studio", "Garden"],
    "Sedinta Foto Familie": ["Studio", "Garden"],
    "Portret Cuplu Craciun": ["Studio"],
    "Interviu Video": ["Studio", "Business Center"],
    "Reclama Social Media": ["Studio", "Business Center"]
}


def filtrare_locatii(locatii, nume_pachet):
    tipuri = LOCATII_PACHET.get(nume_pachet)

    if not tipuri:
        return locatii

    sufixe = tuple(" " + tip for tip in tipuri)

    return [
        (id_locatie, denumire)
        for id_locatie, denumire in locatii
        if re.sub(r" \d+$", "", denumire).endswith(sufixe)
    ]


def selectare_locatie(rng, locatii_posibile, status_proiect):
    if status_proiect == "Nou" or not locatii_posibile:
        return None

    if rng.random() < 0.05:
        return None

    return rng.choice(locatii_posibile)[0]


def selectare_servicii(rng, servicii, pachet, status_proiect):
    if status_proiect in ("Nou", "Anulat"):
        return []

    _, _, nr_p, nr_v, _, _ = pachet

    l_servicii = []

    for s in servicii:

        id_serviciu, nume, pret, unitate, activ = s

        if not activ:
            continue

        if nume in SERVICII_FOTO and nr_p == 0:
            continue

        if nume in SERVICII_VIDEO and nr_v == 0:
            continue

        l_servicii.append(s)

    nr = rng.choices(
        [0, 1, 2, 3, 4],
        weights=[20, 30, 30, 15, 5],
        k=1
    )[0]

    selectat = rng.sample(
        l_servicii,
        k=min(nr, len(l_servicii))
    )

    l_servicii_alese = []

    for s in selectat:

        id_serviciu, nume, pret, unitate, activ = s

        if unitate == "fisier":
            nr_buc = rng.randint(1, 5)
        else:
            nr_buc = 1

        l_servicii_alese.append((
            id_serviciu,
            nr_buc,
            pret
        ))

    return l_servicii_alese


def generare_proiecte(conn, nr):
    rng = random.Random(config.RNG_SEED)

    with conn.cursor() as cursor:

        cursor.execute("""
                       SELECT c.id_client,
                              c.tip_client,
                              g.titlu_grad
                       FROM client c
                                JOIN grad_loialitate g
                                     ON c.id_grad_loialitate = g.id_grad
                       ORDER BY c.id_client
                       """)

        clienti = cursor.fetchall()

        cursor.execute("""
                       SELECT id_pachet,
                              denumire_pachet,
                              nr_foto_incluse,
                              nr_video_incluse,
                              termen_livrare_zile,
                              CAST(activ AS NUMBER)
                       FROM pachet
                       ORDER BY id_pachet
                       """)

        pachete = cursor.fetchall()

        cursor.execute("""
                       SELECT s.id_serviciu,
                              s.denumire_serviciu,
                              s.pret_unitar,
                              u.denumire_unitate,
                              CAST(s.activ AS NUMBER)
                       FROM serviciu_extra s
                                JOIN unitate_serviciu u
                                     ON s.id_unitate = u.id_unitate
                       ORDER BY s.id_serviciu
                       """)

        servicii = cursor.fetchall()

        cursor.execute("""
                       SELECT id_locatie, denumire_locatie
                       FROM locatie
                       ORDER BY id_locatie
                       """)

        locatii = cursor.fetchall()

        cursor.execute("""
                       SELECT denumire_status_proiect,
                              id_status_proiect
                       FROM status_proiect
                       """)

        status_proiect = dict(cursor.fetchall())

    if not clienti or not pachete or not servicii or not locatii:
        raise ValueError("lipsa date.")

    # locatii compatibile cu fiecare pachet
    locatii_pe_pachet = {
        p[1]: filtrare_locatii(locatii, p[1])
        for p in pachete
    }

    # asociere id serviciu - denumire serviciu
    nume_servicii = {
        s[0]: s[1]
        for s in servicii
    }

    prob_clienti = list(accumulate([
        PROB_ACTIVITATE_CLIENT[c[2]]
        for c in clienti
    ]))

    date, ponderi_date = generare_distributie_date()

    l_proiecte = []
    l_proiecte_servicii = []

    for idx in range(1, nr + 1):

        id_client, tip_client, grad = rng.choices(
            clienti,
            cum_weights=prob_clienti,
            k=1
        )[0]

        status = rng.choices(
            list(PROB_STATUS_PROIECT.keys()),
            weights=list(PROB_STATUS_PROIECT.values()),
            k=1
        )[0]

        data_proiect = generare_data_proiect(
            rng, status, date, ponderi_date
        )

        pachet = selectare_pachet(
            rng, pachete, tip_client, data_proiect
        )

        id_pachet, nume_pachet, _, _, termen_livrare, _ = pachet

        servicii_selectate = selectare_servicii(
            rng, servicii, pachet, status
        )

        # verificam daca proiectul beneficiaza de livrare urgenta
        livrare_urgenta = any(
            nume_servicii[id_serviciu] == "Livrare urgenta"
            for id_serviciu, _, _ in servicii_selectate
        )

        if livrare_urgenta:
            termen_livrare //= 2

        data_livrare = generare_data_livrare(
            rng, status, data_proiect, termen_livrare
        )

        id_locatie = selectare_locatie(
            rng, locatii_pe_pachet[nume_pachet], status
        )

        ref = f"GEN-PROIECT-{idx:07d}"

        l_proiecte.append((
            id_client,
            id_pachet,
            data_proiect,
            status_proiect[status],
            id_locatie,
            data_livrare,
            ref
        ))

        for id_serviciu, nr_buc, pret in servicii_selectate:
            l_proiecte_servicii.append((
                ref,
                id_serviciu,
                nr_buc,
                pret
            ))

    return l_proiecte, l_proiecte_servicii


def inserare_proiecte(conn):
    proiecte, servicii_proiecte = generare_proiecte(
        conn,
        config.PROFIL_SELECTAT.nr_proiecte
    )

    validare_sau_inserare(
        conn,
        "proiect_media",
        """
        SELECT id_client,
               id_pachet,
               data_proiect,
               id_status_proiect,
               id_locatie,
               data_livrare,
               observatii
        FROM proiect_media
        """,
        """
        INSERT INTO proiect_media (id_client,
                                   id_pachet,
                                   data_proiect,
                                   id_status_proiect,
                                   id_locatie,
                                   data_livrare,
                                   observatii)
        VALUES (:1, :2, :3, :4,
                :5, :6, :7)
        """,
        proiecte
    )

    with conn.cursor() as cursor:
        cursor.execute("""
                       SELECT observatii, id_proiect
                       FROM proiect_media
                       """)

        id_proiecte = dict(cursor.fetchall())

    servicii = [
        (
            id_proiecte[ref],
            id_serviciu,
            nr_buc,
            pret
        )
        for ref, id_serviciu, nr_buc, pret
        in servicii_proiecte
    ]

    validare_sau_inserare(
        conn,
        "serviciu_proiect",
        """
        SELECT id_proiect,
               id_serviciu,
               cantitate,
               pret_aplicat
        FROM serviciu_proiect
        """,
        """
        INSERT INTO serviciu_proiect (id_proiect,
                                      id_serviciu,
                                      cantitate,
                                      pret_aplicat)
        VALUES (:1, :2, :3, :4)
        """,
        servicii
    )

    print(f"Proiecte: {len(proiecte)}")
    print(f"Servicii-proiecte: {len(servicii)}")
