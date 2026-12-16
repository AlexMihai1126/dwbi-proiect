from db.oracle_conn import oltp_cursor
from services.date_utils import format_timestamp


def list_proiecte_paginated(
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
                SELECT pm.id_proiect,
                       pm.id_client,
                       cl.nume,
                       pm.id_pachet,
                       p.denumire_pachet,
                       pm.data_proiect,
                       pm.id_status_proiect,
                       sp.denumire_status_proiect,
                       pm.id_locatie,
                       NVL(l.denumire_locatie, '-'),
                       pm.data_livrare,
                       pm.observatii
                FROM proiect_media pm
                JOIN client cl ON cl.id_client = pm.id_client
                JOIN pachet p ON p.id_pachet = pm.id_pachet
                JOIN status_proiect sp ON sp.id_status_proiect = pm.id_status_proiect
                LEFT JOIN locatie l ON l.id_locatie = pm.id_locatie
                WHERE pm.id_proiect = :id_filter
            """, {"id_filter": id_filter})
        else:
            cur.execute("""
                SELECT pm.id_proiect,
                       pm.id_client,
                       cl.nume,
                       pm.id_pachet,
                       p.denumire_pachet,
                       pm.data_proiect,
                       pm.id_status_proiect,
                       sp.denumire_status_proiect,
                       pm.id_locatie,
                       NVL(l.denumire_locatie, '-'),
                       pm.data_livrare,
                       pm.observatii
                FROM proiect_media pm
                JOIN client cl ON cl.id_client = pm.id_client
                JOIN pachet p ON p.id_pachet = pm.id_pachet
                JOIN status_proiect sp ON sp.id_status_proiect = pm.id_status_proiect
                LEFT JOIN locatie l ON l.id_locatie = pm.id_locatie
                ORDER BY pm.id_proiect DESC
                OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY
            """, {"offset": offset, "per_page": per_page})

        rows = [
            {
                "id_proiect": r[0],
                "id_client": r[1],
                "client_nume": r[2],
                "id_pachet": r[3],
                "pachet_den": r[4],
                "data_proiect": format_timestamp(r[5]),
                "id_status_proiect": r[6],
                "status_den": r[7],
                "id_locatie": r[8],
                "locatie_den": r[9],
                "data_livrare": format_timestamp(r[10]),
                "observatii": r[11] or "",
            }
            for r in cur.fetchall()
        ]
        has_next = False if id_filter is not None else (len(rows) == per_page)
        return rows, has_next


def verifica_pachet(cur, ident, pachet):
    if ident:
        cur.execute("SELECT id_pachet FROM proiect_media WHERE id_proiect=:pr FOR UPDATE", pr=ident)
        proiect = cur.fetchone()
        if not proiect:
            raise ValueError("Proiectul nu mai există.")
        if proiect[0] == pachet:
            return
        cur.execute("SELECT id_factura FROM factura WHERE id_proiect=:pr", pr=ident)
        if cur.fetchone():
            raise ValueError("Pachetul nu poate fi schimbat după facturare.")
    cur.execute("SELECT activ FROM pachet WHERE id_pachet=:id_p FOR UPDATE", id_p=pachet)
    row = cur.fetchone()
    if not row or not row[0]:
        raise ValueError("Alege un pachet activ.")


def insert_proiect(cur, payload: dict) -> int:
    out_id = cur.var(int)
    cur.execute("""
        INSERT INTO proiect_media (
            id_client, id_pachet, data_proiect, id_status_proiect,
            id_locatie, data_livrare, observatii
        ) VALUES (
            :id_client, :id_pachet, :data_proiect, :id_status_proiect,
            :id_locatie, :data_livrare, :observatii
        )
        RETURNING id_proiect INTO :out_id
    """, {**payload, "out_id": out_id})
    return int(out_id.getvalue()[0])


def update_proiect(cur, id_proiect: int, payload: dict) -> None:
    cur.execute("""
        UPDATE proiect_media
        SET id_client = :id_client,
            id_pachet = :id_pachet,
            data_proiect = :data_proiect,
            id_status_proiect = :id_status_proiect,
            id_locatie = :id_locatie,
            data_livrare = :data_livrare,
            observatii = :observatii
        WHERE id_proiect = :id_proiect
    """, {**payload, "id_proiect": id_proiect})
    if cur.rowcount != 1:
        raise ValueError("Proiectul nu mai există.")


def delete_proiect(id_proiect: int) -> None:
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("DELETE FROM proiect_media WHERE id_proiect = :id_proiect", {"id_proiect": id_proiect})
        if cur.rowcount != 1:
            raise ValueError("Proiectul nu mai există.")
