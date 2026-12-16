import re
from decimal import Decimal

from db.oracle_conn import oltp_cursor
from services.date_utils import format_timestamp


def list_plati_paginated(page=1, per_page=15, id_filter=None):
    params = {"id_filter": id_filter}
    selectie = "WHERE pl.id_plata = :id_filter"
    if id_filter is None:
        selectie = "ORDER BY pl.id_plata DESC OFFSET :offset ROWS FETCH NEXT :lim ROWS ONLY"
        params = {"offset": (max(1, page) - 1) * per_page, "lim": per_page + 1}
    with oltp_cursor() as (_, cur):
        cur.execute(f"""
            SELECT pl.id_plata, pl.id_factura, f.serie AS serie_factura, f.id_proiect,
                   pl.data_plata, pl.suma, pl.id_metoda_plata, mp.denumire_metoda_plata AS metoda_den,
                   pl.id_status_plata, st.denumire_status_plata AS status_den,
                   pl.referinta_tranzactie AS referinta, pl.observatii,
                   sf.denumire_status_factura AS status_factura
            FROM (SELECT * FROM plata pl {selectie}) pl
            JOIN factura f ON f.id_factura = pl.id_factura
            JOIN status_factura sf ON sf.id_status_factura = f.id_status_factura
            JOIN metoda_plata mp ON mp.id_metoda_plata = pl.id_metoda_plata
            JOIN status_plata st ON st.id_status_plata = pl.id_status_plata
            ORDER BY pl.id_plata DESC
        """, params)
        coloane = [c[0].lower() for c in cur.description]
        rows = [dict(zip(coloane, r)) for r in cur]
        for r in rows:
            r["data_plata"] = format_timestamp(r["data_plata"])
            r["suma"] = f'{r["suma"]:.2f}'
        return rows[:per_page], len(rows) > per_page


# Același calcul pentru previzualizarea și emiterea facturii.
TOTAL_PROIECT = """
    p.pret_baza + NVL((
        SELECT SUM(sp.cantitate * sp.pret_aplicat)
        FROM serviciu_proiect sp WHERE sp.id_proiect = pm.id_proiect
    ), 0)
"""


def _proiecte(cur, q, limit):
    # Separăm căutările exacte, pentru a putea folosi cheile și indexul pe serie.
    if re.fullmatch(r"#?P[0-9]{1,10}", q, re.I):
        return [int(q.upper().split("P")[1])]
    if re.fullmatch(r"#?[0-9]{1,10}", q):
        cur.execute("SELECT id_proiect FROM factura WHERE id_factura = :id_f",
                    id_f=int(q.lstrip("#")))
    elif q.startswith("#") or q.isdigit():
        return []
    elif not q:
        cur.execute("""
            SELECT f.id_proiect FROM factura f
            WHERE f.id_status_factura IN (
                SELECT id_status_factura FROM status_factura
                WHERE denumire_status_factura IN ('Trimisa', 'Partial')
            )
            ORDER BY f.id_factura DESC FETCH FIRST :lim ROWS ONLY
        """, lim=limit)
    else:
        # Facturile emise manual pot avea și alte prefixe decât cele generate.
        cur.execute("SELECT id_proiect FROM factura WHERE serie=:serie", serie=q.upper())
        exact = cur.fetchone()
        if exact:
            return [exact[0]]
        if re.match(r"^(F[0-9]|SM-)", q, re.I):
            cur.execute("""
                SELECT id_proiect FROM factura WHERE serie LIKE :serie
                ORDER BY serie FETCH FIRST :lim ROWS ONLY
            """, serie=q.upper() + "%", lim=limit)
            return [r[0] for r in cur]
        cur.execute("""
            SELECT pm.id_proiect
            FROM proiect_media pm
            JOIN client c ON c.id_client = pm.id_client
            JOIN pachet p ON p.id_pachet = pm.id_pachet
            WHERE INSTR(UPPER(c.nume), UPPER(:q)) > 0
               OR INSTR(UPPER(p.denumire_pachet), UPPER(:q)) > 0
            ORDER BY pm.id_proiect DESC FETCH FIRST :lim ROWS ONLY
        """, q=q, lim=limit)
    return [r[0] for r in cur]


def search_proiecte_facturi(query: str, limit: int = 15) -> list[dict]:
    with oltp_cursor() as (_, cur):
        ids = _proiecte(cur, (query or "").strip()[:127], limit)
        if not ids:
            return []
        binds = ", ".join(f":p{i}" for i in range(len(ids)))
        cur.execute(f"""
            SELECT pm.id_proiect, c.nume, p.denumire_pachet, f.id_factura, f.serie,
                   sf.denumire_status_factura, COALESCE(f.total, {TOTAL_PROIECT}),
                   NVL((SELECT SUM(pl.suma) FROM plata pl
                        JOIN status_plata s ON s.id_status_plata = pl.id_status_plata
                        WHERE pl.id_factura = f.id_factura
                          AND s.denumire_status_plata = 'Confirmata'), 0)
            FROM proiect_media pm
            JOIN client c ON c.id_client = pm.id_client
            JOIN pachet p ON p.id_pachet = pm.id_pachet
            LEFT JOIN factura f ON f.id_proiect = pm.id_proiect
            LEFT JOIN status_factura sf ON sf.id_status_factura = f.id_status_factura
            WHERE pm.id_proiect IN ({binds})
            ORDER BY pm.id_proiect DESC
        """, ids)
        items = []
        for proiect, client, pachet, factura, serie, status, total, achitat in cur:
            titlu = f"#{factura} · {serie}" if factura else "Fără factură"
            items.append({
                "id_proiect": proiect, "id_factura": factura, "status": status,
                "label": f"{titlu} · #P{proiect} · {client} · {pachet}",
                "total": total, "achitat": achitat,
                "sold": round(total - achitat, 2),
            })
        return items


def _factura(cur, proiect, factura, acord, initiala, confirmare):
    if proiect:
        cur.execute("SELECT id_proiect FROM proiect_media WHERE id_proiect = :id_p FOR UPDATE",
                    id_p=proiect)
        if not cur.fetchone():
            raise ValueError(f"Proiectul #P{proiect} nu există.")
        cur.execute("SELECT id_factura FROM factura WHERE id_proiect = :id_p", id_p=proiect)
        row = cur.fetchone()
        if row:
            if acord:
                raise ValueError("Proiectul are deja factură. Selectează din nou factura.")
            factura = row[0]
        else:
            if not acord:
                raise ValueError("Proiectul nu are factură. Confirmă emiterea înainte de a salva.")
            cur.execute(f"""
                SELECT {TOTAL_PROIECT} FROM proiect_media pm
                JOIN pachet p ON p.id_pachet = pm.id_pachet
                WHERE pm.id_proiect = :id_p
            """, id_p=proiect)
            total = cur.fetchone()[0]
            out_id = cur.var(int)
            cur.execute("""
                INSERT INTO factura (id_proiect, serie, data_emitere, data_scadenta, total, id_status_factura)
                VALUES (:id_p, :serie, SYSTIMESTAMP, SYSTIMESTAMP + INTERVAL '14' DAY, :total,
                       (SELECT id_status_factura FROM status_factura WHERE denumire_status_factura = 'Trimisa'))
                RETURNING id_factura INTO :out_id
            """, id_p=proiect, serie=f"SM-{proiect}", total=total, out_id=out_id)
            return int(out_id.getvalue()[0])

    cur.execute("""
        SELECT s.denumire_status_factura FROM factura f
        JOIN status_factura s ON s.id_status_factura = f.id_status_factura
        WHERE f.id_factura = :id_f FOR UPDATE OF f.id_factura
    """, id_f=factura)
    row = cur.fetchone()
    if not row:
        raise ValueError(f"Factura #{factura} nu există.")
    status = row[0]
    if status == "Emisa" and acord:
        cur.execute("""
            UPDATE factura SET id_status_factura =
                (SELECT id_status_factura FROM status_factura WHERE denumire_status_factura = 'Trimisa')
            WHERE id_factura = :id_f
        """, id_f=factura)
        # O factură emisă poate avea deja plăți. Triggerul va recalcula soldul.
        status = "Trimisa"
    if (factura != initiala and status not in ("Trimisa", "Partial")) or (
        confirmare and status in ("Emisa", "Anulata")
    ):
        raise ValueError(f"Factura #{factura} are statusul „{status}”. Alege o factură trimisă sau parțial achitată.")
    return factura


def salveaza_plata(id_plata, proiect, factura, acord, payload):
    # Aceeași tranzacție pentru factură, plată și recalcularea declanșată de triggeri.
    with oltp_cursor(autocommit=True) as (_, cur):
        initiala = status_vechi = None
        if id_plata:
            cur.execute("""
                SELECT p.id_factura, s.denumire_status_plata FROM plata p
                JOIN status_plata s ON s.id_status_plata = p.id_status_plata
                WHERE p.id_plata = :id_plata FOR UPDATE OF p.id_plata
            """, id_plata=id_plata)
            row = cur.fetchone()
            if not row:
                raise ValueError("Plata nu mai există.")
            initiala, status_vechi = row

        cur.execute("SELECT denumire_status_plata FROM status_plata WHERE id_status_plata = :id_s",
                    id_s=payload["id_status_plata"])
        row = cur.fetchone()
        if not row:
            raise ValueError("Statusul plății nu există.")
        status = row[0]
        if not id_plata and status == "Rambursata":
            raise ValueError("O plată nouă nu poate avea statusul Rambursată.")
        id_factura = _factura(cur, proiect, factura, acord, initiala, status == "Confirmata")
        date = dict(payload, id_factura=id_factura)
        if status == "Confirmata":
            cur.execute("""
                SELECT f.total - NVL((
                    SELECT SUM(p.suma) FROM plata p
                    JOIN status_plata s ON s.id_status_plata = p.id_status_plata
                    WHERE p.id_factura = f.id_factura AND s.denumire_status_plata = 'Confirmata'
                    AND p.id_plata <> :exceptie
                ), 0) FROM factura f WHERE f.id_factura = :id_f
            """, id_f=id_factura, exceptie=id_plata or 0)
            disponibil = Decimal(str(cur.fetchone()[0]))
            if date["suma"] > disponibil:
                raise ValueError(f"Suma depășește soldul disponibil de {disponibil:.2f} lei.")

        if not id_plata:
            out_id = cur.var(int)
            cur.execute("""
                INSERT INTO plata (id_factura, data_plata, suma, id_metoda_plata,
                                   referinta_tranzactie, id_status_plata, observatii)
                VALUES (:id_factura, :data_plata, :suma, :id_metoda_plata,
                        :referinta_tranzactie, :id_status_plata, :observatii)
                RETURNING id_plata INTO :out_id
            """, {**date, "out_id": out_id})
            id_plata = int(out_id.getvalue()[0])
        else:
            # La rambursare eliberăm întâi soldul. La confirmare verificăm
            # suma și factura noi, după ce am efectuat celelalte modificări.
            schimbare = status != status_vechi
            if schimbare and status != "Confirmata":
                cur.callproc("pkg_billing.schimba_status_plata", [id_plata, status])
            date.pop("id_status_plata")
            cur.execute("""
                UPDATE plata SET id_factura = :id_factura, data_plata = :data_plata,
                    suma = :suma, id_metoda_plata = :id_metoda_plata,
                    referinta_tranzactie = :referinta_tranzactie, observatii = :observatii
                WHERE id_plata = :id_plata
            """, {**date, "id_plata": id_plata})
            if schimbare and status == "Confirmata":
                cur.callproc("pkg_billing.schimba_status_plata", [id_plata, status])
        return id_plata, id_factura


def delete_plata(id_plata: int) -> None:
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("DELETE FROM plata WHERE id_plata = :id_plata", id_plata=id_plata)
        if cur.rowcount != 1:
            raise ValueError("Plata nu mai există.")
