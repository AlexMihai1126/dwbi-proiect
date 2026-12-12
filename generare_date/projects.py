import random

from calendar import monthrange
from datetime import datetime, timedelta, time
from itertools import accumulate

import config

from database import insert_or_validate


CLIENT_ACTIVITY_WEIGHTS = {
    "Standard": 1,
    "Bronze": 2,
    "Silver": 4,
    "Gold": 7,
    "Platinum": 12
}

MONTH_WEIGHTS = [
    4, 5, 6, 7, 10, 11,
    12, 12, 11, 8, 6, 8
]

PROJECT_STATUS_WEIGHTS = {
    "Nou": 2,
    "Programat": 3,
    "In desfasurare": 1,
    "In editare": 2,
    "Finalizat": 84,
    "Anulat": 8
}

PREFERRED_PF = {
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

PREFERRED_PJ = {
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

PHOTO_SERVICES = {
    "Foto retouch extra",
    "Retus avansat portret",
    "Editare foto premium",
    "Album foto premium",
    "Print foto 20x30",
    "Selectie foto preview",
    "Fotograf suplimentar",
    "Livrare fisiere RAW"
}

VIDEO_SERVICES = {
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

def build_date_distribution():

    start = config.START_DATE
    end = config.END_DATE - timedelta(days=1)

    dates = []
    weights = []

    current = start

    while current <= end:

        dates.append(current)

        days_in_month = monthrange(
            current.year,
            current.month
        )[1]

        weights.append(
            MONTH_WEIGHTS[current.month - 1]
            / days_in_month
        )

        current += timedelta(days=1)

    return dates, list(accumulate(weights))


def random_timestamp(rng, day):

    return datetime.combine(
        day,
        time(
            hour=rng.randint(9, 18),
            minute=rng.choice([0, 15, 30, 45])
        )
    )


def generate_project_date(rng, status, dates, date_weights):

    reference = config.END_DATE

    if status == "Nou":
        return None

    if status == "Programat":
        day = reference + timedelta(
            days=rng.randint(1, 60)
        )

    elif status == "In desfasurare":
        day = reference

    elif status == "In editare":
        day = reference - timedelta(
            days=rng.randint(1, 14)
        )

    else:
        day = rng.choices(
            dates,
            cum_weights=date_weights,
            k=1
        )[0]

    return random_timestamp(rng, day)

def generate_delivery_date(rng, status, project_date, deadline):

    if status != "Finalizat":
        return None

    available_days = (
        config.END_DATE - project_date.date()
    ).days

    delivery_days = rng.randint(
        0,
        min(deadline, available_days)
    )

    return project_date + timedelta(
        days=delivery_days
    )

def select_package(rng, packages, client_type, project_date):

    preferred = (
        PREFERRED_PF
        if client_type == "PF"
        else PREFERRED_PJ
    )

    candidates = []
    weights = []

    for package in packages:

        package_id, name, photos, videos, deadline, active = package

        if not active:

            historical_christmas = (
                name == "Portret Cuplu Craciun"
                and project_date is not None
                and project_date.month == 12
                and project_date.year < config.END_DATE.year
            )

            if not historical_christmas:
                continue

        candidates.append(package)

        if name == "Portret Cuplu Craciun":
            weights.append(8 if client_type == "PF" else 1)
        else:
            weights.append(6 if name in preferred else 1)

    return rng.choices(
        candidates,
        weights=weights,
        k=1
    )[0]

LOCATION_PREFERENCES = {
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


def select_location(rng, locations, package_name, status):

    if status == "Nou":
        return None

    # Some projects have no recorded location
    if rng.random() < 0.05:
        return None

    preferred = LOCATION_PREFERENCES.get(package_name)

    if preferred:

        candidates = [
            location
            for location in locations
            if any(
                category in location[1]
                for category in preferred
            )
        ]

        if not candidates:
            return None

        return rng.choice(candidates)[0]

    return rng.choice(locations)[0]

def select_services(rng, services, package, status):

    if status in ("Nou", "Anulat"):
        return []

    _, _, photos, videos, _, _ = package

    candidates = []

    for service in services:

        service_id, name, price, unit, active = service

        if not active:
            continue

        if name in PHOTO_SERVICES and photos == 0:
            continue

        if name in VIDEO_SERVICES and videos == 0:
            continue

        candidates.append(service)

    count = rng.choices(
        [0, 1, 2, 3, 4],
        weights=[20, 30, 30, 15, 5],
        k=1
    )[0]

    selected = rng.sample(
        candidates,
        k=min(count, len(candidates))
    )

    result = []

    for service in selected:

        service_id, name, price, unit, active = service

        if unit == "fisier":
            quantity = rng.randint(1, 5)
        else:
            quantity = 1

        result.append((
            service_id,
            quantity,
            price
        ))

    return result

def generate_projects(connection, count):

    rng = random.Random(config.RANDOM_SEED)

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT c.id_client,
                   c.tip_client,
                   g.titlu_grad
            FROM client c
            JOIN grad_loialitate g
                ON c.id_grad_loialitate = g.id_grad
            ORDER BY c.id_client
        """)

        clients = cursor.fetchall()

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

        packages = cursor.fetchall()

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

        services = cursor.fetchall()

        cursor.execute("""
            SELECT id_locatie, denumire_locatie
            FROM locatie
            ORDER BY id_locatie
        """)

        locations = cursor.fetchall()

        cursor.execute("""
            SELECT denumire_status_proiect,
                   id_status_proiect
            FROM status_proiect
        """)

        statuses = dict(cursor.fetchall())

    if not clients or not packages or not locations:
        raise ValueError("Missing prerequisite data.")

    client_weights = list(accumulate([
        CLIENT_ACTIVITY_WEIGHTS[client[2]]
        for client in clients
    ]))

    dates, date_weights = build_date_distribution()

    projects = []
    project_services = []

    for index in range(1, count + 1):

        client_id, client_type, loyalty = rng.choices(
            clients,
            cum_weights=client_weights,
            k=1
        )[0]

        status = rng.choices(
            list(PROJECT_STATUS_WEIGHTS.keys()),
            weights=list(PROJECT_STATUS_WEIGHTS.values()),
            k=1
        )[0]

        project_date = generate_project_date(
            rng, status, dates, date_weights
        )

        package = select_package(
            rng, packages, client_type, project_date
        )

        package_id, package_name, _, _, deadline, _ = package

        delivery_date = generate_delivery_date(
            rng, status, project_date, deadline
        )

        location_id = select_location(
            rng, locations, package_name, status
        )

        reference = f"GEN-PROIECT-{index:07d}"

        projects.append((
            client_id,
            package_id,
            project_date,
            statuses[status],
            location_id,
            delivery_date,
            reference
        ))

        selected_services = select_services(
            rng, services, package, status
        )

        for service_id, quantity, price in selected_services:

            project_services.append((
                reference,
                service_id,
                quantity,
                price
            ))

    return projects, project_services

def populate_projects(connection):

    projects, project_services = generate_projects(
        connection,
        config.PROFILE.projects
    )

    insert_or_validate(
        connection,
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
        INSERT INTO proiect_media (
            id_client,
            id_pachet,
            data_proiect,
            id_status_proiect,
            id_locatie,
            data_livrare,
            observatii
        )
        VALUES (
            :1, :2, :3, :4,
            :5, :6, :7
        )
        """,
        projects
    )

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT observatii, id_proiect
            FROM proiect_media
        """)

        project_ids = dict(cursor.fetchall())

    service_rows = [
        (
            project_ids[reference],
            service_id,
            quantity,
            price
        )
        for reference, service_id, quantity, price
        in project_services
    ]

    insert_or_validate(
        connection,
        "serviciu_proiect",
        """
        SELECT id_proiect,
               id_serviciu,
               cantitate,
               pret_aplicat
        FROM serviciu_proiect
        """,
        """
        INSERT INTO serviciu_proiect (
            id_proiect,
            id_serviciu,
            cantitate,
            pret_aplicat
        )
        VALUES (:1, :2, :3, :4)
        """,
        service_rows
    )

    print(f"Projects: {len(projects)}")
    print(f"Project services: {len(service_rows)}")