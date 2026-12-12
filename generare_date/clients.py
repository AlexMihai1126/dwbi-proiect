import random
import re
import unicodedata

from faker import Faker

import config

from database import insert_or_validate
from geography import MAJOR_CITIES


LOYALTY_WEIGHTS = {
    "Standard": 61,
    "Bronze": 18,
    "Silver": 12,
    "Gold": 7,
    "Platinum": 2
}

def generate_email(name, index):
    normalized = unicodedata.normalize("NFKD", name)

    normalized = (
        normalized.encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )

    normalized = re.sub(
        r"[^a-z0-9]+",
        ".",
        normalized
    ).strip(".")

    normalized = normalized[:40].strip(".") or "client"

    return f"{normalized}.{index}@example.com"

def generate_address(fake, rng, city, county, client_type):

    if client_type == "PF":
        street = fake.street_address()
    else:
        street = (
            f"{fake.street_name()} "
            f"Nr. {rng.randint(1, 200)}"
        )

    street = street.replace("\n", ", ").strip()

    if city == "Bucuresti":
        address = (
            f"{street}, {city}, "
            f"Sector {rng.randint(1, 6)}"
        )
    else:
        address = f"{street}, {city}, Jud. {county}"

    return address[:255]

def generate_clients(connection, count):

    rng = random.Random(config.RANDOM_SEED)

    fake = Faker(config.FAKER_LOCALE)
    fake.seed_instance(config.RANDOM_SEED)

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT titlu_grad, id_grad
            FROM grad_loialitate
        """)

        loyalty_ids = dict(cursor.fetchall())

        cursor.execute("""
            SELECT o.denumire_oras,
                   j.denumire_judet
            FROM oras o
            JOIN judet j
                ON o.id_judet = j.id_judet
            ORDER BY o.id_oras
        """)

        cities = cursor.fetchall()

    city_weights = [
        12 if city[0] in MAJOR_CITIES else 1
        for city in cities
    ]

    # Exact client type distribution
    pf_count = int(count * config.PF_RATIO)
    pj_count = count - pf_count

    client_types = (
        ["PF"] * pf_count +
        ["PJ"] * pj_count
    )

    rng.shuffle(client_types)

    clients = []

    for index, client_type in enumerate(
        client_types,
        start=1
    ):

        if client_type == "PF":
            name = (
                f"{fake.first_name()} "
                f"{fake.last_name()}"
            )

            cui = None

        else:
            name = fake.company()

            # Synthetic fiscal identifier
            cui = f"TEST{index:08d}"

        name = name.strip()[:127]

        email = generate_email(name, index)

        # Synthetic, non-dialable phone number
        phone = f"000{index:07d}"

        loyalty = rng.choices(
            list(LOYALTY_WEIGHTS.keys()),
            weights=list(LOYALTY_WEIGHTS.values()),
            k=1
        )[0]

        city, county = rng.choices(
            cities,
            weights=city_weights,
            k=1
        )[0]

        address = generate_address(
            fake,
            rng,
            city,
            county,
            client_type
        )

        clients.append((
            name,
            email,
            phone,
            client_type,
            loyalty_ids[loyalty],
            cui,
            address,
            None
        ))

    return clients

def populate_clients(connection):

    clients = generate_clients(
        connection,
        config.PROFILE.clients
    )

    insert_or_validate(
        connection,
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
        INSERT INTO client (
            nume,
            email,
            telefon,
            tip_client,
            id_grad_loialitate,
            cui,
            adresa,
            observatii
        )
        VALUES (
            :1, :2, :3, :4,
            :5, :6, :7, :8
        )
        """,
        clients
    )

    print(f"Clients: {len(clients)}")

    print(
        f"Individuals: "
        f"{sum(c[3] == 'PF' for c in clients)}"
    )

    print(
        f"Companies: "
        f"{sum(c[3] == 'PJ' for c in clients)}"
    )