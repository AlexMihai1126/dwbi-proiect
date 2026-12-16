from decimal import Decimal

from db.oracle_conn import oltp_cursor
from repositories.catalog_repo import proiect_liber, randuri, verifica_rand
from repositories.plata_repo import TOTAL_PROIECT


def lista(q, pagina, limita=15):
    conditie = ""
    params = dict(start_rand=(pagina-1)*limita, limita=limita+1)
    if q:
        if q.upper().startswith("#P") and q[2:].isdigit():
            conditie = "WHERE id_proiect=:ident"
            params["ident"] = int(q[2:])
        elif q.lstrip("#").isdigit():
            conditie = "WHERE id_factura=:ident OR serie=:serie"
            params.update(ident=int(q.lstrip("#")), serie=q)
        else:
            conditie = "WHERE INSTR(UPPER(serie),UPPER(:serie))>0"
            params["serie"] = q
    with oltp_cursor() as (_, cur):
        cur.execute(f"""
            SELECT f.id_factura,f.serie,f.id_proiect,c.nume,f.data_emitere,f.data_scadenta,
                   sf.denumire_status_factura AS stare,f.total,
                   NVL((SELECT SUM(pl.suma) FROM plata pl
                        JOIN status_plata s ON s.id_status_plata=pl.id_status_plata
                        WHERE pl.id_factura=f.id_factura AND s.denumire_status_plata='Confirmata'),0) AS achitat
            FROM (SELECT * FROM factura {conditie} ORDER BY id_factura DESC
                  OFFSET :start_rand ROWS FETCH NEXT :limita ROWS ONLY) f
            JOIN status_factura sf ON sf.id_status_factura=f.id_status_factura
            JOIN proiect_media pm ON pm.id_proiect=f.id_proiect
            JOIN client c ON c.id_client=pm.id_client ORDER BY f.id_factura DESC
        """, params)
        date = randuri(cur)
        return date[:limita], len(date)>limita


def emite(ident, date, trimite, afisat):
    with oltp_cursor(autocommit=True) as (_, cur):
        proiect_liber(cur, ident)
        cur.execute(f"""
            SELECT {TOTAL_PROIECT} FROM proiect_media pm JOIN pachet p ON p.id_pachet=pm.id_pachet
            WHERE pm.id_proiect=:pr
        """, pr=ident)
        total = cur.fetchone()[0]
        if total >= 100000000:
            raise ValueError("Totalul proiectului depășește limita facturii.")
        if Decimal(str(total)) != afisat:
            raise ValueError("Totalul s-a modificat. Reîncarcă proiectul și verifică suma înainte de emitere.")
        cur.execute("""
            INSERT INTO factura (id_proiect,serie,data_emitere,data_scadenta,total,id_status_factura)
            VALUES (:pr,:serie,:emitere,:scadenta,:total,
              (SELECT id_status_factura FROM status_factura WHERE denumire_status_factura=:stare))
        """, pr=ident, total=total, stare="Trimisa" if trimite else "Emisa", **date)


def modifica(ident, factura, actiune, date=None):
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("""
            SELECT s.denumire_status_factura FROM factura f
            JOIN status_factura s ON s.id_status_factura=f.id_status_factura
            WHERE f.id_proiect=:pr AND f.id_factura=:fact FOR UPDATE OF f.id_factura
        """, pr=ident, fact=factura)
        row = cur.fetchone()
        if not row:
            raise ValueError("Factura nu mai există pe acest proiect.")
        cur.execute("SELECT 1 FROM plata WHERE id_factura=:fact FETCH FIRST 1 ROW ONLY", fact=factura)
        if cur.fetchone():
            raise ValueError("Factura are plăți asociate. Modificările sunt blocate.")
        if actiune == "sterge":
            cur.execute("DELETE FROM factura WHERE id_factura=:fact", fact=factura)
        elif row[0] == "Anulata":
            raise ValueError("Factura este anulată.")
        elif actiune == "editare":
            cur.execute("""
                UPDATE factura SET serie=:serie, data_emitere=:emitere, data_scadenta=:scadenta
                WHERE id_factura=:fact
            """, fact=factura, **date)
        elif actiune == "anulare" or (actiune == "trimitere" and row[0] == "Emisa"):
            cur.execute("""
                UPDATE factura SET id_status_factura=
                    (SELECT id_status_factura FROM status_factura WHERE denumire_status_factura=:stare)
                WHERE id_factura=:fact
            """, fact=factura, stare="Anulata" if actiune=="anulare" else "Trimisa")
        else:
            raise ValueError("Această schimbare de status nu este permisă.")
        verifica_rand(cur)
