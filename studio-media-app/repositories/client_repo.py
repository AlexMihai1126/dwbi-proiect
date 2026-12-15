from db.oracle_conn import oltp_cursor


def list_clienti_paginated(
    page: int = 1,
    per_page: int = 15,
    id_filter: int | None = None,
) -> tuple[list[dict], bool]:
    page = max(1, page)
    per_page = max(1, per_page)
    offset = (page - 1) * per_page

    with oltp_cursor() as (_, cur):
        if id_filter is not None:
            cur.execute("""
                SELECT c.id_client,
                       c.nume,
                       c.email,
                       c.telefon,
                       c.tip_client,
                       c.id_grad_loialitate,
                       g.titlu_grad,
                       c.cui,
                       c.adresa,
                       c.observatii
                FROM client c
                JOIN grad_loialitate g ON g.id_grad = c.id_grad_loialitate
                WHERE c.id_client = :id_filter
            """, {"id_filter": id_filter})
        else:
            cur.execute("""
                SELECT c.id_client,
                       c.nume,
                       c.email,
                       c.telefon,
                       c.tip_client,
                       c.id_grad_loialitate,
                       g.titlu_grad,
                       c.cui,
                       c.adresa,
                       c.observatii
                FROM client c
                JOIN grad_loialitate g ON g.id_grad = c.id_grad_loialitate
                ORDER BY c.id_client DESC
                OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY
            """, {"offset": offset, "per_page": per_page})

        rows = [
            {
                "id_client": r[0],
                "nume": r[1],
                "email": r[2],
                "telefon": r[3],
                "tip_client": r[4],
                "id_grad_loialitate": r[5],
                "titlu_grad": r[6],
                "cui": r[7] or "",
                "adresa": r[8] or "",
                "observatii": r[9] or "",
            }
            for r in cur.fetchall()
        ]
        has_next = False if id_filter is not None else (len(rows) == per_page)
        return rows, has_next


def insert_client(payload: dict) -> None:
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("""
            INSERT INTO client (
                nume, email, telefon, tip_client,
                id_grad_loialitate, cui, adresa, observatii
            ) VALUES (
                :nume, :email, :telefon, :tip_client,
                :id_grad_loialitate, :cui, :adresa, :observatii
            )
        """, payload)


def update_client(id_client: int, payload: dict) -> None:
    params = {**payload, "id_client": id_client}
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("""
            UPDATE client
            SET nume = :nume,
                email = :email,
                telefon = :telefon,
                tip_client = :tip_client,
                id_grad_loialitate = :id_grad_loialitate,
                cui = :cui,
                adresa = :adresa,
                observatii = :observatii
            WHERE id_client = :id_client
        """, params)

def search_clienti(query: str, limit: int = 25) -> list[dict]:
    q = (query or "").strip()
    with oltp_cursor() as (_, cur):
        if q.isdigit():
            cur.execute("""
                SELECT id_client, nume, email
                FROM client
                WHERE id_client = :id_val
                FETCH FIRST :lim ROWS ONLY
            """, {"id_val": int(q), "lim": limit})
        elif q:
            cur.execute("""
                SELECT id_client, nume, email
                FROM client
                WHERE UPPER(nume) LIKE UPPER(:pattern)
                   OR UPPER(email) LIKE UPPER(:pattern)
                ORDER BY id_client DESC
                FETCH FIRST :lim ROWS ONLY
            """, {"pattern": f"%{q}%", "lim": limit})
        else:
            cur.execute("""
                SELECT id_client, nume, email
                FROM client
                ORDER BY id_client DESC
                FETCH FIRST :lim ROWS ONLY
            """, {"lim": limit})

        return [
            {"id": r[0], "label": f"#{r[0]} - {r[1]} ({r[2]})"}
            for r in cur.fetchall()
        ]

def client_exists(id_client: int) -> bool:
    with oltp_cursor() as (_, cur):
        cur.execute("SELECT 1 FROM client WHERE id_client = :id_client", {"id_client": id_client})
        return cur.fetchone() is not None

def delete_client(id_client: int) -> None:
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("DELETE FROM client WHERE id_client = :id_client", {"id_client": id_client})
