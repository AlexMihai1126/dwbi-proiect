import random
import re
import unicodedata

from faker import Faker

import config

from db import validare_sau_inserare
from locatii import ORASE_MARI

PROB_LOIALITATE = {
    "Standard": 61,
    "Bronze": 18,
    "Silver": 12,
    "Gold": 7,
    "Platinum": 2
}


def generare_email(nume, idx):
    normalizat = unicodedata.normalize("NFKD", nume)

    normalizat = (
        normalizat.encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )

    normalizat = re.sub(
        r"[^a-z0-9]+",
        ".",
        normalizat
    ).strip(".")

    if normalizat.endswith((".srl", ".sa")):
        baza, sufix = normalizat.rsplit(".", 1)
        baza = baza[:36].strip(".")
        normalizat = f"{baza}.{sufix}"
    else:
        normalizat = normalizat[:40].strip(".") or "client"

    return f"{normalizat}.{idx}@example.com"


def generare_adresa(faker, rng, oras, judet, tip_client):
    if tip_client == "PF":
        strada = faker.street_address()
    else:
        strada = (
            f"{faker.street_name()} "
            f"Nr. {rng.randint(1, 200)}"
        )

    strada = strada.replace("\n", ", ").strip()

    if oras == "Bucuresti":
        addr = (
            f"{strada}, {oras}, "
            f"Sector {rng.randint(1, 6)}"
        )
    else:
        addr = f"{strada}, {oras}, Jud. {judet}"

    return addr[:255]


def generare_clienti(conn, nr_total):
    rng = random.Random(config.RNG_SEED)

    faker = Faker(config.FAKER_LOCALE)
    faker.seed_instance(config.RNG_SEED)

    with conn.cursor() as cursor:

        cursor.execute("""
                       SELECT titlu_grad, id_grad
                       FROM grad_loialitate
                       """)

        id_grad_loialitate = dict(cursor.fetchall())

        cursor.execute("""
                       SELECT o.denumire_oras,
                              j.denumire_judet
                       FROM oras o
                                JOIN judet j
                                     ON o.id_judet = j.id_judet
                       ORDER BY o.id_oras
                       """)

        orase = cursor.fetchall()

    ponderi_orase = [
        12 if o[0] in ORASE_MARI else 1
        for o in orase
    ]

    nr_pf = int(nr_total * config.PROCENT_PF)
    nr_pj = nr_total - nr_pf

    tip_clienti = (
            ["PF"] * nr_pf +
            ["PJ"] * nr_pj
    )

    rng.shuffle(tip_clienti)

    l_clienti = []

    for idx, tip_client in enumerate(
            tip_clienti,
            start=1
    ):

        if tip_client == "PF":
            nume = (
                f"{faker.first_name()} "
                f"{faker.last_name()}"
            )

            cui = None

        else:
            nume = faker.company()

            cui = f"TEST{idx:08d}"

        nume = nume.strip()[:127]

        if tip_client == "PJ" and not nume.endswith((" SRL", " SA")):
            nume = re.sub(r" [A-Z]{2,}$", "", nume)
            nume = f"{nume[:123].rstrip()} SRL"

        email = generare_email(nume, idx)

        nr_tel = f"000{idx:07d}"

        grad = rng.choices(
            list(PROB_LOIALITATE.keys()),
            weights=list(PROB_LOIALITATE.values()),
            k=1
        )[0]

        oras, judet = rng.choices(
            orase,
            weights=ponderi_orase,
            k=1
        )[0]

        addr = generare_adresa(
            faker,
            rng,
            oras,
            judet,
            tip_client
        )

        l_clienti.append((
            nume,
            email,
            nr_tel,
            tip_client,
            id_grad_loialitate[grad],
            cui,
            addr,
            None
        ))

    return l_clienti


def inserare_clienti(conn):
    clienti = generare_clienti(
        conn,
        config.PROFIL_SELECTAT.nr_clienti
    )

    validare_sau_inserare(
        conn,
        "client",
        """
        SELECT nume,
               email,
               telefon,
               tip_client,
               id_grad_loialitate,
               cui,
               adresa,
               observatii
        FROM client
        """,
        """
        INSERT INTO client (nume,
                            email,
                            telefon,
                            tip_client,
                            id_grad_loialitate,
                            cui,
                            adresa,
                            observatii)
        VALUES (:1, :2, :3, :4,
                :5, :6, :7, :8)
        """,
        clienti
    )

    print(f"Nr de clienti inserat: {len(clienti)}")

    print(
        f"PF: "
        f"{sum(c[3] == 'PF' for c in clienti)}"
    )

    print(
        f"PJ: "
        f"{sum(c[3] == 'PJ' for c in clienti)}"
    )
