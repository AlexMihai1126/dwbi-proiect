import time
from db.oracle_conn import oltp_cursor

_CACHE = {"ts": 0.0, "data": None}
TTL_SECONDS = 30.0


def get_all_lookups(force_refresh: bool = False) -> dict:
    now = time.monotonic()
    if not force_refresh and _CACHE["data"] is not None and (now - _CACHE["ts"]) < TTL_SECONDS:
        return _CACHE["data"]

    with oltp_cursor() as (_, cur):
        cur.execute("SELECT id_grad, titlu_grad FROM grad_loialitate ORDER BY id_grad")
        grade = [{"id": r[0], "label": f"{r[0]} - {r[1]}"} for r in cur.fetchall()]

        cur.execute("""
            SELECT id_client, nume, email
            FROM client
            ORDER BY id_client DESC
            FETCH FIRST 100 ROWS ONLY
        """)
        clienti = [{"id": r[0], "label": f"#{r[0]} - {r[1]} ({r[2]})"} for r in cur.fetchall()]

        cur.execute("SELECT id_pachet, denumire_pachet, pret_baza, activ FROM pachet ORDER BY id_pachet")
        pachete = [{"id": r[0], "label": f"#{r[0]} - {r[1]} ({r[2]})", "activ": r[3]} for r in cur]

        cur.execute("""
            SELECT id_status_proiect, denumire_status_proiect
            FROM status_proiect
            ORDER BY id_status_proiect
        """)
        status_proiecte = [{"id": r[0], "label": f"{r[0]} - {r[1]}"} for r in cur.fetchall()]

        cur.execute("""
            SELECT l.id_locatie,
                   NVL(l.denumire_locatie, 'Fără denumire'),
                   o.denumire_oras,
                   j.denumire_judet
            FROM locatie l
            JOIN oras o ON o.id_oras = l.id_oras
            JOIN judet j ON j.id_judet = o.id_judet
            ORDER BY l.id_locatie DESC
            FETCH FIRST 100 ROWS ONLY
        """)
        locatii = [{"id": r[0], "label": f"#{r[0]} - {r[1]} ({r[2]}, {r[3]})"} for r in cur.fetchall()]


        cur.execute("SELECT id_metoda_plata, denumire_metoda_plata FROM metoda_plata ORDER BY id_metoda_plata")
        metode = [{"id": r[0], "label": f"{r[0]} - {r[1]}"} for r in cur.fetchall()]

        cur.execute("SELECT id_status_plata, denumire_status_plata FROM status_plata ORDER BY id_status_plata")
        status_plati = [{"id": r[0], "label": f"{r[0]} - {r[1]}"} for r in cur.fetchall()]

    data = {
        "grade": grade,
        "clienti": clienti,
        "pachete": pachete,
        "status_proiecte": status_proiecte,
        "locatii": locatii,
        "metode": metode,
        "status_plati": status_plati,
    }
    _CACHE["ts"] = now
    _CACHE["data"] = data
    return data


def invalidate_lookups_cache() -> None:
    _CACHE["ts"] = 0.0

def search_locatii(query: str, limit: int = 25) -> list[dict]:
    q = (query or "").strip()
    with oltp_cursor() as (_, cur):
        if q.isdigit():
            cur.execute("""
                SELECT l.id_locatie,
                       NVL(l.denumire_locatie, 'Fără denumire'),
                       o.denumire_oras,
                       j.denumire_judet
                FROM locatie l
                JOIN oras o ON o.id_oras = l.id_oras
                JOIN judet j ON j.id_judet = o.id_judet
                WHERE l.id_locatie = :id_val
                FETCH FIRST :lim ROWS ONLY
            """, {"id_val": int(q), "lim": limit})
        elif q:
            cur.execute("""
                SELECT l.id_locatie,
                       NVL(l.denumire_locatie, 'Fără denumire'),
                       o.denumire_oras,
                       j.denumire_judet
                FROM locatie l
                JOIN oras o ON o.id_oras = l.id_oras
                JOIN judet j ON j.id_judet = o.id_judet
                WHERE UPPER(l.denumire_locatie) LIKE UPPER(:pattern)
                   OR UPPER(o.denumire_oras) LIKE UPPER(:pattern)
                ORDER BY l.id_locatie DESC
                FETCH FIRST :lim ROWS ONLY
            """, {"pattern": f"%{q}%", "lim": limit})
        else:
            cur.execute("""
                SELECT l.id_locatie,
                       NVL(l.denumire_locatie, 'Fără denumire'),
                       o.denumire_oras,
                       j.denumire_judet
                FROM locatie l
                JOIN oras o ON o.id_oras = l.id_oras
                JOIN judet j ON j.id_judet = o.id_judet
                ORDER BY l.id_locatie DESC
                FETCH FIRST :lim ROWS ONLY
            """, {"lim": limit})

        return [
            {"id": r[0], "label": f"#{r[0]} - {r[1]} ({r[2]}, {r[3]})"}
            for r in cur.fetchall()
        ]

def create_locatie_if_new(cur, raw_text: str) -> int:
    parti = [p.strip() for p in raw_text.split(",")]
    if len(parti) not in (2, 3, 4) or not all(parti):
        raise ValueError("Pentru o locație nouă scrie denumirea, adresa și orașul, separate prin virgule.")
    denumire = parti[0]
    adresa, oras = (parti[1], parti[2]) if len(parti) >= 3 else ("Necunoscut", parti[1])
    judet = parti[3] if len(parti) == 4 else None
    cur.execute("""
        SELECT o.id_oras
        FROM oras o JOIN judet j ON j.id_judet = o.id_judet
        WHERE NLSSORT(o.denumire_oras,'NLS_SORT=BINARY_AI') = NLSSORT(:oras,'NLS_SORT=BINARY_AI')
          AND (:judet IS NULL OR NLSSORT(j.denumire_judet,'NLS_SORT=BINARY_AI') =
                                 NLSSORT(:judet,'NLS_SORT=BINARY_AI'))
        FETCH FIRST 2 ROWS ONLY
    """, oras=oras, judet=judet)
    gasite = cur.fetchall()
    if not gasite:
        raise ValueError("Orașul nu a fost găsit. Verifică numele sau alege o locație existentă.")
    if len(gasite) > 1:
        raise ValueError("Există mai multe orașe cu acest nume. Scrie denumire, adresă, oraș, județ.")
    out_id = cur.var(int)
    cur.execute("""
        INSERT INTO locatie (denumire_locatie, adresa, id_oras)
        VALUES (:denumire, :adresa, :id_oras)
        RETURNING id_locatie INTO :out_id
    """, denumire=denumire, adresa=adresa, id_oras=gasite[0][0], out_id=out_id)
    return int(out_id.getvalue()[0])
