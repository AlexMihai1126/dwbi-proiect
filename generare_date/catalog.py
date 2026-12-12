from database import insert_or_validate


# Name, price, duration, photos, videos, delivery, active
PACKAGES = [
    # Reused from the original project
    ("Basic Foto",              350,   60,  30, 0,  7, 1),
    ("Standard Foto",           650,  120,  60, 0, 10, 1),
    ("Foto + Video",           1200,  180,  50, 1, 14, 1),
    ("Eveniment Corporate",    2500,  480, 200, 2, 21, 1),
    ("Reclama Social Media",    800,   90,   0, 1,  7, 1),
    ("Portret Cuplu Craciun",    350,   60,  15, 1,  7, 0),

    # Portrait and lifestyle
    ("Portret Individual",      300,   60,  20, 0,  7, 1),
    ("Sedinta Foto Familie",    500,   90,  40, 0, 10, 1),

    # Private events
    ("Nunta Foto",             4500,  720, 600, 0, 45, 1),
    ("Nunta Foto + Video",      7500,  960, 800, 3, 60, 1),
    ("Botez Foto + Video",      2800,  480, 300, 2, 30, 1),
    ("Cununie Civila",           900,  180, 100, 0, 14, 1),
    ("Absolvire",                800,  180, 100, 0, 14, 1),

    # Commercial photography
    ("Portrete Corporate",     1500,  240,  50, 0, 10, 1),
    ("Fotografie Produs",      1200,  240,  40, 0, 14, 1),
    ("Fotografie Imobiliara",    700,  120,  30, 0,  5, 1),

    # Automotive
    ("Fotografie Auto",         850,  180,  40, 0, 10, 1),
    ("Eveniment Motorsport",   3000,  600, 300, 2, 21, 1),

    # Video production
    ("Social Media Reels",      950,  180,   0, 3, 10, 1),
    ("Interviu Video",          1800,  240,   0, 2, 14, 1)
]

# Name, description, price, unit, extra duration, active
EXTRA_SERVICES = [
    # Reused from the original project
    (
        "Livrare urgenta",
        "Reducere termen livrare cu 50%",
        250, "proiect", None, 1
    ),
    (
        "Foto retouch extra",
        "Fotografie suplimentar editata",
        25, "fisier", None, 1
    ),
    (
        "Video extra",
        "Clip video suplimentar",
        300, "fisier", None, 1
    ),
    (
        "Retus avansat portret",
        "Retus detaliat pe portrete/produse",
        50, "fisier", None, 1
    ),
    (
        "Prelungire durata eveniment cu 1h",
        "Timp adaugat la sedinta",
        150, "proiect", 60, 1
    ),
    (
        "Unghi suplimentar video",
        "Unghi secundar",
        300, "proiect", None, 0
    ),

    # Photo editing
    (
        "Editare foto premium",
        "Procesare individuala avansata",
        40, "fisier", None, 1
    ),

    # Video editing
    (
        "Clip vertical",
        "Versiune video pentru social media",
        200, "fisier", None, 1
    ),
    (
        "Teaser video",
        "Clip promotional de scurta durata",
        350, "fisier", None, 1
    ),
    (
        "Subtitrare video",
        "Adaugare subtitrari pentru un clip",
        100, "fisier", None, 1
    ),
    (
        "Muzica licentiata",
        "Licentiere muzica pentru productie",
        150, "proiect", None, 1
    ),

    # Physical and digital delivery
    (
        "Album foto premium",
        "Album fotografic personalizat",
        450, "proiect", None, 1
    ),
    (
        "Print foto 20x30",
        "Fotografie imprimata pe hartie premium",
        30, "fisier", None, 1
    ),
    (
        "Galerie online extinsa",
        "Acces la galerie pentru 12 luni",
        150, "proiect", None, 1
    ),
    (
        "Arhivare extinsa",
        "Pastrarea fisierelor pentru 24 de luni",
        250, "proiect", None, 1
    ),

    # Complimentary services
    (
        "Consultanta initiala",
        "Discutie privind conceptul proiectului",
        0, "proiect", 30, 1
    ),
    (
        "Selectie foto preview",
        "Selectie preliminara pentru client",
        0, "proiect", None, 1
    ),
    (
        "Livrare digitala",
        "Transfer electronic al materialelor",
        0, "proiect", None, 1
    ),

    # Production services
    (
        "Filmari cu drona",
        "Captura video aeriana",
        600, "proiect", 30, 1
    ),
    (
        "Fotograf suplimentar",
        "Al doilea fotograf pentru eveniment",
        1200, "proiect", None, 1
    ),
    (
        "Videograf suplimentar",
        "Al doilea operator video",
        1500, "proiect", None, 1
    ),
    (
        "Iluminare profesionala",
        "Echipament suplimentar de iluminare",
        250, "proiect", None, 1
    ),
    (
        "Fundal personalizat",
        "Fundal dedicat sedintei foto",
        150, "proiect", None, 1
    ),
    (
        "Machiaj profesional",
        "Pregatire pentru sedinta foto",
        300, "proiect", 60, 1
    ),
    (
        "Deplasare regionala",
        "Cost suplimentar de transport",
        250, "proiect", None, 1
    ),
    (
        "Inchiriere studio",
        "Acces suplimentar la studio",
        300, "proiect", None, 1
    ),

    # Advanced post-production
    (
        "Color grading cinematic",
        "Procesare cromatica avansata",
        400, "fisier", None, 1
    ),
    (
        "Editare audio profesionala",
        "Curatare si procesare audio",
        250, "fisier", None, 1
    ),
    (
        "Timelapse",
        "Captura si procesare secventa timelapse",
        350, "fisier", 60, 1
    ),
    (
        "Livrare fisiere RAW",
        "Livrarea materialelor foto originale",
        500, "proiect", None, 1
    )
]

def populate_catalog(connection):

    insert_or_validate(
        connection,
        "pachet",
        """
        SELECT denumire_pachet,
               pret_baza,
               durata_min,
               nr_foto_incluse,
               nr_video_incluse,
               termen_livrare_zile,
               CAST(activ AS NUMBER)
        FROM pachet
        """,
        """
        INSERT INTO pachet (
            denumire_pachet,
            pret_baza,
            durata_min,
            nr_foto_incluse,
            nr_video_incluse,
            termen_livrare_zile,
            activ
        )
        VALUES (
            :1, :2, :3, :4, :5, :6,
            CAST(:7 AS BOOLEAN)
        )
        """,
        PACKAGES
    )

    # Retrieve unit identifiers from lookup table
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT denumire_unitate, id_unitate
            FROM unitate_serviciu
        """)

        units = dict(cursor.fetchall())

    # Replace unit names with foreign keys
    service_rows = [
        (
            name,
            description,
            price,
            units[unit],
            duration,
            active
        )
        for name, description, price, unit, duration, active
        in EXTRA_SERVICES
    ]

    insert_or_validate(
        connection,
        "serviciu_extra",
        """
        SELECT denumire_serviciu,
               descriere,
               pret_unitar,
               id_unitate,
               durata_suplimentara_min,
               CAST(activ AS NUMBER)
        FROM serviciu_extra
        """,
        """
        INSERT INTO serviciu_extra (
            denumire_serviciu,
            descriere,
            pret_unitar,
            id_unitate,
            durata_suplimentara_min,
            activ
        )
        VALUES (
            :1, :2, :3, :4, :5,
            CAST(:6 AS BOOLEAN)
        )
        """,
        service_rows
    )

    print(f"Packages: {len(PACKAGES)}")
    print(f"Extra services: {len(EXTRA_SERVICES)}")