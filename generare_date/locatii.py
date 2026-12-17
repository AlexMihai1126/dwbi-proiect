import pandas as pd
import unicodedata
import random

from faker import Faker

import config

from db import validare_sau_inserare

TIP_LOCATII = {
    "Event Hall": 25,
    "Hotel": 20,
    "Studio": 15,
    "Conference Center": 15,
    "Restaurant": 10,
    "Garden": 10,
    "Business Center": 5
}

NUME_LOCATII = [
    "Nova",
    "Panorama",
    "Royal",
    "Grand",
    "Urban",
    "Luna",
    "Atlas",
    "Elysium",
    "Aurora",
    "Crystal",
    "Harmony",
    "Prestige",
    "Imperial",
    "Lumina",
    "Velvet",
    "Skyline",
    "Aria",
    "Central",
    "Infinity",
    "Lotus",
    "Gardenia",
    "Belvedere",
    "Riviera",
    "Platinum",
    "Vista"
]

ORASE_MARI = {
    "Bucuresti",
    "Cluj-Napoca",
    "Timisoara",
    "Iasi",
    "Brasov",
    "Constanta",
    "Sibiu",
    "Craiova",
    "Oradea",
    "Ploiesti"
}

def normalizare(nume):
    nume = unicodedata.normalize("NFKD", nume)
    nume = nume.encode("ascii", "ignore").decode("ascii")
    nume = nume.strip().upper()

    for p in ("JUDETUL ", "MUNICIPIUL ", "ORASUL ", "ORAS "):
        nume = nume.removeprefix(p)

    return nume.strip().title()


def incarcare_date():
    df = pd.read_excel(
        config.FISIER_SIRUTA,
        engine="xlrd"
    )

    judete = df[
        (df["TIP"] == 40) &
        (df["NIV"] == 1)
    ]

    orase = df[
        (df["NIV"] == 2) &
        (
            df["TIP"].isin([1, 2, 4]) |
            (df["SIRUTA"] == 179132)
        )
    ]

    l_judete = [
        (
            int(id_judet),
            normalizare(denumire)
        )
        for id_judet, denumire in judete[
            ["JUD", "DENLOC"]
        ].itertuples(index=False, name=None)
    ]

    l_orase = [
        (
            int(id_oras),
            normalizare(denumire),
            int(id_judet)
        )
        for id_oras, denumire, id_judet in orase[
            ["SIRUTA", "DENLOC", "JUD"]
        ].itertuples(index=False, name=None)
    ]

    return l_judete, l_orase

def generare_locatii(orase, nr_locatii):
    rng = random.Random(config.RNG_SEED)

    faker = Faker(config.FAKER_LOCALE)
    faker.seed_instance(config.RNG_SEED)

    l_locatii = []
    nume_folosite = set()

    orase_mari = {}

    for o in orase:
        id_jud = o[2]
        orase_mari.setdefault(id_jud, o)

    l_orase_mari = list(orase_mari.values())

    l_orase_ramase = [
        o for o in orase
        if o not in l_orase_mari
    ]

    rng.shuffle(l_orase_ramase)

    l_orase = l_orase_mari + l_orase_ramase

    ponderi = [
        12 if o[1] in ORASE_MARI else 1
        for o in orase
    ]

    for i in range(nr_locatii):

        if i < len(l_orase):
            o = l_orase[i]
        else:
            o = rng.choices(
                orase,
                weights=ponderi,
                k=1
            )[0]

        id_oras, nume_oras, _ = o

        tip_locatie = rng.choices(
            list(TIP_LOCATII.keys()),
            weights=list(TIP_LOCATII.values()),
            k=1
        )[0]

        nume_locatie = rng.choice(NUME_LOCATII)

        str_nume_locatie = f"{nume_locatie} {tip_locatie}"

        nr_locatie_duplicata = 2
        str_nume_locatie_c = str_nume_locatie

        while (id_oras, str_nume_locatie) in nume_folosite:
            str_nume_locatie = f"{str_nume_locatie_c} {nr_locatie_duplicata}"
            nr_locatie_duplicata += 1

        nume_folosite.add((id_oras, str_nume_locatie))

        addr = f"{faker.street_name()} Nr. {faker.random_int(1, 200)}"

        if nume_oras == "Bucuresti":
            addr += f", Sector {rng.randint(1, 6)}"

        l_locatii.append((
            str_nume_locatie,
            addr,
            id_oras
        ))

    return l_locatii

def inserare_locatii(conn):

    judete, orase = incarcare_date()

    locatii = generare_locatii(
        orase,
        config.PROFIL_SELECTAT.nr_locatii
    )

    validare_sau_inserare(
        conn,
        "judet",
        """
        SELECT id_judet, denumire_judet
        FROM judet
        """,
        """
        INSERT INTO judet (
            id_judet,
            denumire_judet
        )
        VALUES (:1, :2)
        """,
        judete
    )

    validare_sau_inserare(
        conn,
        "oras",
        """
        SELECT id_oras, denumire_oras, id_judet
        FROM oras
        """,
        """
        INSERT INTO oras (
            id_oras,
            denumire_oras,
            id_judet
        )
        VALUES (:1, :2, :3)
        """,
        orase
    )

    validare_sau_inserare(
        conn,
        "locatie",
        """
        SELECT denumire_locatie, adresa, id_oras
        FROM locatie
        """,
        """
        INSERT INTO locatie (
            denumire_locatie,
            adresa,
            id_oras
        )
        VALUES (:1, :2, :3)
        """,
        locatii
    )