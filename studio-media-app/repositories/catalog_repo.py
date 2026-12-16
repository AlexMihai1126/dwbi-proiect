from db.oracle_conn import oltp_cursor
from repositories.plata_repo import TOTAL_PROIECT


CATALOG = {
    "pachete": ("pachet", "id_pachet", "denumire_pachet"),
    "servicii": ("serviciu_extra", "id_serviciu", "denumire_serviciu"),
}


def randuri(cur):
    chei = [c[0].lower() for c in cur.description]
    return [dict(zip(chei, r)) for r in cur]


def catalog(tip, cautare, editare):
    tabel, pk, den = CATALOG[tip]
    with oltp_cursor() as (_, cur):
        unitati = []
        extra = join = ""
        if tip == "servicii":
            cur.execute("SELECT id_unitate, denumire_unitate FROM unitate_serviciu ORDER BY id_unitate")
            unitati = cur.fetchall()
            extra = ", u.denumire_unitate"
            join = "JOIN unitate_serviciu u ON u.id_unitate = t.id_unitate"
        cur.execute(f"""
            SELECT t.*, t.{pk} AS ident, t.{den} AS nume {extra}
            FROM {tabel} t {join}
            WHERE :q IS NULL OR INSTR(UPPER(t.{den}), UPPER(:q)) > 0 OR TO_CHAR(t.{pk}) = :q
            ORDER BY t.{pk} DESC
        """, q=cautare)
        lista = randuri(cur)
        ales = next((r for r in lista if r["ident"] == editare), None)
        if editare and not ales:
            raise ValueError("Înregistrarea nu mai există.")
        return dict(lista=lista, unitati=unitati, ales=ales or {})


def salveaza_catalog(tip, ident, date):
    # Numele coloanelor provin exclusiv din date_catalog, niciodată din cheile formularului.
    tabel, pk, _ = CATALOG[tip]
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute("SELECT data_type FROM user_tab_columns WHERE table_name=:t AND column_name='ACTIV'",
                    t=tabel.upper())
        if cur.fetchone()[0] == "BOOLEAN":
            date["activ"] = bool(date["activ"])
        if ident:
            coloane = ", ".join(f"{k} = :{k}" for k in date)
            cur.execute(f"UPDATE {tabel} SET {coloane} WHERE {pk} = :ident", **date, ident=ident)
            verifica_rand(cur)
            return ident
        out_id = cur.var(int)
        valori = ", ".join(":" + k for k in date)
        cur.execute(f"INSERT INTO {tabel} ({', '.join(date)}) VALUES ({valori}) RETURNING {pk} INTO :nou",
                    **date, nou=out_id)
        return int(out_id.getvalue()[0])


def verifica_rand(cur):
    if cur.rowcount != 1:
        raise ValueError("Înregistrarea nu mai există. Reîncarcă pagina.")


def sterge_catalog(tip, ident):
    tabel, pk, _ = CATALOG[tip]
    with oltp_cursor(autocommit=True) as (_, cur):
        cur.execute(f"DELETE FROM {tabel} WHERE {pk}=:ident", ident=ident)
        verifica_rand(cur)


def proiect_liber(cur, ident):
    # Același blocaj ca la emiterea automată din secțiunea Plăți.
    cur.execute("SELECT id_proiect FROM proiect_media WHERE id_proiect=:pr FOR UPDATE", pr=ident)
    if not cur.fetchone():
        raise ValueError("Proiectul nu există.")
    cur.execute("SELECT id_factura FROM factura WHERE id_proiect=:pr", pr=ident)
    if cur.fetchone():
        raise ValueError("Proiectul este deja facturat. Nu se mai pot modifica serviciile sau emite altă factură.")


def asociaza(ident, serviciu, cantitate, valoare, editare):
    with oltp_cursor(autocommit=True) as (_, cur):
        proiect_liber(cur, ident)
        if editare:
            cur.execute("""
                UPDATE serviciu_proiect SET cantitate=:cant, pret_aplicat=:pret
                WHERE id_proiect=:pr AND id_serviciu=:sv
            """, cant=cantitate, pret=valoare, pr=ident, sv=serviciu)
            verifica_rand(cur)
        else:
            cur.execute("SELECT activ, pret_unitar FROM serviciu_extra WHERE id_serviciu=:sv FOR UPDATE",
                        sv=serviciu)
            row = cur.fetchone()
            if not row or not row[0]:
                raise ValueError("Alege un serviciu activ.")
            cur.execute("""
                INSERT INTO serviciu_proiect (id_proiect,id_serviciu,cantitate,pret_aplicat)
                VALUES (:pr,:sv,:cant,:pret)
            """, pr=ident, sv=serviciu, cant=cantitate, pret=row[1] if valoare is None else valoare)


def elimina(ident, serviciu):
    with oltp_cursor(autocommit=True) as (_, cur):
        proiect_liber(cur, ident)
        cur.execute("DELETE FROM serviciu_proiect WHERE id_proiect=:pr AND id_serviciu=:sv",
                    pr=ident, sv=serviciu)
        verifica_rand(cur)


def detalii(ident):
    with oltp_cursor() as (_, cur):
        cur.execute(f"""
            SELECT pm.id_proiect, c.nume, p.denumire_pachet, p.pret_baza, {TOTAL_PROIECT} AS estimat,
                   f.id_factura, f.serie, f.data_emitere, f.data_scadenta, f.total,
                   sf.denumire_status_factura AS stare
            FROM proiect_media pm JOIN client c ON c.id_client=pm.id_client
            JOIN pachet p ON p.id_pachet=pm.id_pachet
            LEFT JOIN factura f ON f.id_proiect=pm.id_proiect
            LEFT JOIN status_factura sf ON sf.id_status_factura=f.id_status_factura
            WHERE pm.id_proiect=:pr
        """, pr=ident)
        proiecte = randuri(cur)
        if not proiecte:
            raise ValueError("Nu există un proiect cu acest ID.")
        proiect = proiecte[0]
        cur.execute("""
            SELECT sp.id_serviciu, s.denumire_serviciu, u.denumire_unitate,
                   sp.cantitate, sp.pret_aplicat, sp.cantitate * sp.pret_aplicat AS subtotal
            FROM serviciu_proiect sp JOIN serviciu_extra s ON s.id_serviciu=sp.id_serviciu
            JOIN unitate_serviciu u ON u.id_unitate=s.id_unitate
            WHERE sp.id_proiect=:pr ORDER BY s.denumire_serviciu
        """, pr=ident)
        linii = randuri(cur)
        disponibile, plati = [], []
        if not proiect["id_factura"]:
            cur.execute("""
                SELECT s.id_serviciu,s.denumire_serviciu,s.pret_unitar,u.denumire_unitate,s.activ
                FROM serviciu_extra s JOIN unitate_serviciu u ON u.id_unitate=s.id_unitate
                WHERE NOT EXISTS (SELECT 1 FROM serviciu_proiect sp
                                  WHERE sp.id_proiect=:pr AND sp.id_serviciu=s.id_serviciu)
                ORDER BY s.denumire_serviciu
            """, pr=ident)
            disponibile = [r for r in randuri(cur) if r["activ"]]
        else:
            cur.execute("""
                SELECT p.id_plata, p.data_plata, p.suma, s.denumire_status_plata AS stare
                FROM plata p JOIN status_plata s ON s.id_status_plata=p.id_status_plata
                WHERE p.id_factura=:fact ORDER BY p.id_plata DESC
            """, fact=proiect["id_factura"])
            plati = randuri(cur)
        return dict(proiect=proiect, linii=linii, disponibile=disponibile, plati=plati,
                    achitat=sum(r["suma"] for r in plati if r["stare"] == "Confirmata"))
