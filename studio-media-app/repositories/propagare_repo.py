"""Citirea celor două scheme se face din aceeași sesiune DW_ADMIN."""

# Aceleași coloane și transformări ca în PKG_ETL.PROPAGA_MODIFICARI.
# Identificatorii folosiți la construirea SQL provin exclusiv din acest dicționar.
SURSE = {
    "plata": (
        """
        SELECT p.id_plata AS id, p.suma,
               p.id_status_plata || ' - ' || s.denumire_status_plata AS stare,
               p.id_metoda_plata || ' - ' || m.denumire_metoda_plata AS metoda,
               TO_CHAR(p.data_plata, 'YYYYMMDD') AS zi,
               f.serie, f.id_proiect, pm.id_client, pm.id_pachet,
               NVL(pm.id_locatie, 0) AS id_locatie
        FROM oltp_admin.plata p
        JOIN oltp_admin.factura f ON f.id_factura = p.id_factura
        JOIN oltp_admin.proiect_media pm ON pm.id_proiect = f.id_proiect
        LEFT JOIN oltp_admin.status_plata s ON s.id_status_plata = p.id_status_plata
        LEFT JOIN oltp_admin.metoda_plata m ON m.id_metoda_plata = p.id_metoda_plata
        """,
        """
        SELECT f.id_plata AS id, f.suma_plata AS suma,
               f.id_status_plata || ' - ' || s.denumire_status_plata AS stare,
               f.id_metoda_plata || ' - ' || m.denumire_metoda_plata AS metoda,
               TO_CHAR(f.id_timp) AS zi,
               f.serie_factura AS serie, f.id_proiect, f.id_client,
               f.id_pachet, f.id_locatie
        FROM f_plati f
        LEFT JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
        LEFT JOIN dim_metoda_plata m ON m.id_metoda_plata = f.id_metoda_plata
        """,
        ("suma", "stare", "metoda", "zi", "serie", "id_proiect",
         "id_client", "id_pachet", "id_locatie"),
    ),
    "client": (
        """
        SELECT c.id_client AS id, c.nume, c.tip_client, g.titlu_grad AS grad
        FROM oltp_admin.client c
        JOIN oltp_admin.grad_loialitate g ON g.id_grad = c.id_grad_loialitate
        """,
        "SELECT id_client AS id, nume, tip_client, grad_loialitate AS grad FROM dim_client",
        ("nume", "tip_client", "grad"),
    ),
    "proiect": (
        """
        SELECT p.id_proiect AS id, p.data_proiect, p.data_livrare,
               s.denumire_status_proiect AS stare
        FROM oltp_admin.proiect_media p
        JOIN oltp_admin.status_proiect s ON s.id_status_proiect = p.id_status_proiect
        """,
        "SELECT id_proiect AS id, data_proiect, data_livrare, status_proiect AS stare FROM dim_proiect",
        ("data_proiect", "data_livrare", "stare"),
    ),
}


def ultimul_id(cur, tip):
    sql = {
        "plata": "SELECT MAX(id_plata) FROM oltp_admin.plata",
        "client": "SELECT MAX(id_client) FROM oltp_admin.client",
        "proiect": "SELECT MAX(id_proiect) FROM oltp_admin.proiect_media",
    }
    cur.execute(sql[tip])
    return cur.fetchone()[0]


def citeste_pereche(cur, tip, id_selectat):
    # Un singur SELECT pentru a citi OLTP și DW în același moment.
    oltp, dw, _ = SURSE[tip]
    cur.execute(f"""
        SELECT 'oltp' AS sursa, o.* FROM ({oltp}) o WHERE o.id = :id_selectat
        UNION ALL
        SELECT 'dw' AS sursa, d.* FROM ({dw}) d WHERE d.id = :id_selectat
    """, id_selectat=id_selectat)
    coloane = [col[0].lower() for col in cur.description[2:]]
    rezultat = {"oltp": None, "dw": None}
    for sursa, _, *valori in cur:
        if rezultat[sursa] is not None:
            raise ValueError(f"Există mai multe rânduri pentru ID-ul {id_selectat} în {sursa.upper()}.")
        rezultat[sursa] = dict(zip(coloane, valori))
    return rezultat


def cauta_diferente(cur, tip):
    # Căutare la cerere. DECODE consideră egale două valori NULL.
    oltp, dw, coloane = SURSE[tip]
    conditii = " OR ".join(f"DECODE(o.{c}, d.{c}, 0, 1) = 1" for c in coloane)
    # Pachetul șterge doar plățile. Dimensiunile păstrează rândurile istorice.
    join = "FULL OUTER JOIN" if tip == "plata" else "LEFT JOIN"
    cur.execute(f"""
        SELECT COALESCE(o.id, d.id) AS id,
               CASE WHEN o.id IS NULL THEN 'Ștergere'
                    WHEN d.id IS NULL THEN 'Inserare'
                    ELSE 'Actualizare' END AS operatie
        FROM ({oltp}) o {join} ({dw}) d ON o.id = d.id
        WHERE o.id IS NULL OR d.id IS NULL OR {conditii}
        ORDER BY COALESCE(o.id, d.id) DESC
        FETCH FIRST 10 ROWS ONLY
    """)
    return [{"id": i, "operatie": op} for i, op in cur]


def propaga_modificari(cur):
    # Procedura din 04_pkg_etl.sql face COMMIT sau ROLLBACK intern.
    cur.callproc("dbms_output.enable")
    cur.callproc("pkg_etl.propaga_modificari")


def citeste_jurnal(cur):
    rand = cur.var(str, size=32767)
    status = cur.var(int)
    jurnal = []
    while True:
        cur.callproc("dbms_output.get_line", [rand, status])
        if status.getvalue() != 0:
            return jurnal
        jurnal.append(rand.getvalue() or "")
