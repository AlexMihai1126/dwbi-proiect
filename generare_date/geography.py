import pandas as pd
import unicodedata
import random

from faker import Faker

import config

from database import insert_or_validate

LOCATION_TYPES = {
    "Event Hall": 25,
    "Hotel": 20,
    "Studio": 15,
    "Conference Center": 15,
    "Restaurant": 10,
    "Garden": 10,
    "Business Center": 5
}

LOCATION_NAMES = [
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

MAJOR_CITIES = {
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

def normalize_name(name):
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    name = name.strip().upper()

    for prefix in ("JUDETUL ", "MUNICIPIUL ", "ORASUL ", "ORAS "):
        name = name.removeprefix(prefix)

    return name.strip().title()


def load_geography():
    df = pd.read_excel(
        config.GEOGRAPHY_FILE,
        engine="xlrd"
    )

    # Judete + Bucuresti
    counties = df[
        (df["TIP"] == 40) &
        (df["NIV"] == 1)
    ]

    # Municipii si orase
    cities = df[
        (df["NIV"] == 2) &
        (
            df["TIP"].isin([1, 2, 4]) |
            (df["SIRUTA"] == 179132)
        )
    ]

    county_rows = [
        (
            int(row.JUD),
            normalize_name(row.DENLOC)
        )
        for row in counties.itertuples(index=False)
    ]

    city_rows = [
        (
            int(row.SIRUTA),
            normalize_name(row.DENLOC),
            int(row.JUD)
        )
        for row in cities.itertuples(index=False)
    ]

    return county_rows, city_rows

def generate_locations(cities, count):
    rng = random.Random(config.RANDOM_SEED)

    fake = Faker(config.FAKER_LOCALE)
    fake.seed_instance(config.RANDOM_SEED)

    locations = []
    used_names = set()

    representatives = {}

    for city in cities:
        county_id = city[2]
        representatives.setdefault(county_id, city)

    first_cities = list(representatives.values())

    remaining_cities = [
        city for city in cities
        if city not in first_cities
    ]

    rng.shuffle(remaining_cities)

    ordered_cities = first_cities + remaining_cities

    weights = [
        12 if city[1] in MAJOR_CITIES else 1
        for city in cities
    ]

    for i in range(count):

        # Ensure geographical coverage first
        if i < len(ordered_cities):
            city = ordered_cities[i]
        else:
            city = rng.choices(
                cities,
                weights=weights,
                k=1
            )[0]

        city_id, city_name, _ = city

        location_type = rng.choices(
            list(LOCATION_TYPES.keys()),
            weights=list(LOCATION_TYPES.values()),
            k=1
        )[0]

        brand = rng.choice(LOCATION_NAMES)

        location_name = f"{brand} {location_type}"

        suffix = 2
        base_name = location_name

        while (city_id, location_name) in used_names:
            location_name = f"{base_name} {suffix}"
            suffix += 1

        used_names.add((city_id, location_name))

        address = f"{fake.street_name()} Nr. {fake.random_int(1, 200)}"

        if city_name == "Bucuresti":
            address += f", Sector {rng.randint(1, 6)}"

        locations.append((
            location_name,
            address,
            city_id
        ))

    return locations

def populate_geography(connection):

    counties, cities = load_geography()

    locations = generate_locations(
        cities,
        config.PROFILE.locations
    )

    insert_or_validate(
        connection,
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
        counties
    )

    insert_or_validate(
        connection,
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
        cities
    )

    insert_or_validate(
        connection,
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
        locations
    )