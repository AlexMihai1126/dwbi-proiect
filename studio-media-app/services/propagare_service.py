import re
from datetime import datetime
from threading import Lock

import oracledb
from flask import current_app

from db.oracle_conn import dw_cursor
from repositories import propagare_repo as repo

TIPURI = {"plata": "Plată", "client": "Client", "proiect": "Producție media"}
ETICHETE = {
    "suma": "Sumă (lei)", "stare": "Status", "metoda": "Metodă de plată",
    "zi": "Data plății", "serie": "Serie factură", "id_proiect": "ID proiect",
    "id_client": "ID client", "id_pachet": "ID pachet", "id_locatie": "ID locație",
    "nume": "Nume", "tip_client": "Tip client", "grad": "Grad de loialitate",
    "data_proiect": "Data proiectului", "data_livrare": "Data livrării",
}
# Serverul Flask local poate primi două cereri simultan.
_etl_lock = Lock()


def selectie(tip, valoare):
    if tip not in TIPURI:
        raise ValueError("Alege o plată, un client sau o producție media.")
    text = (valoare or "").strip()
    if not text.isascii() or not text.isdecimal() or len(text) > 10 or int(text) < 1:
        raise ValueError("Introdu un ID întreg pozitiv, de cel mult 10 cifre.")
    return tip, int(text)


def _format(camp, valoare):
    if valoare is None:
        return "—"
    if camp == "suma":
        return f"{valoare:,.2f}".translate(str.maketrans(",.", ".,"))
    if camp == "zi" and len(valoare) == 8:
        return f"{valoare[6:]}.{valoare[4:6]}.{valoare[:4]}"
    if isinstance(valoare, datetime):
        return valoare.strftime("%d.%m.%Y %H:%M:%S") + (
            f".{valoare.microsecond:06d}" if valoare.microsecond else ""
        )
    return str(valoare)


def _citeste(cur, tip, ident):
    pereche = repo.citeste_pereche(cur, tip, ident)
    return {
        sursa: {k: _format(k, v) for k, v in date.items()} if date else None
        for sursa, date in pereche.items()
    }


def compara(tip, ident=None, cauta=False):
    with dw_cursor() as cur:
        diferente = repo.cauta_diferente(cur, tip) if cauta else None
        if diferente:
            ident = diferente[0]["id"]
        if ident is None:
            ident = repo.ultimul_id(cur, tip)
        initial = _citeste(cur, tip, ident) if ident is not None else None
    return {"tip": tip, "ident": ident, "initial": initial, "diferente": diferente}


def rezumat(jurnal):
    # În PKG_ETL, RPAD taie la 40 de caractere descrierile lungi ale operațiilor.
    # Citim numele tabelei și contorul de la final, fără a depinde de separator.
    randuri = []
    for linie in jurnal:
        gasit = re.fullmatch(r"((?:DIM_\w+|F_PLATI)) - (.*?)(\d+)\s*", linie)
        if not gasit:
            continue
        tabela, mesaj, numar = gasit.groups()
        operatie = "Inserări și actualizări"
        if tabela == "DIM_TIMP":
            operatie = "Zile adăugate"
        elif "sterse" in mesaj:
            operatie = "Ștergeri"
        randuri.append((tabela, operatie, int(numar)))
    return randuri


def propaga(tip, ident):
    if not _etl_lock.acquire(blocking=False):
        raise ValueError("O propagare este deja în curs. Verifică din nou după finalizare.")
    try:
        with dw_cursor() as cur:
            initial = _citeste(cur, tip, ident)
            if initial["oltp"] is None and initial["dw"] is None:
                raise ValueError("ID-ul nu există în OLTP sau în DW. Propagarea nu a pornit.")
            repo.propaga_modificari(cur)
            rezultat = {
                "tip": tip, "ident": ident, "initial": initial,
                "moment": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
            }
            # ETL a confirmat deja tranzacția. O eroare de citire nu o anulează.
            try:
                rezultat["final"] = _citeste(cur, tip, ident)
                rezultat["totaluri"] = rezumat(repo.citeste_jurnal(cur))
            except (oracledb.Error, ValueError):
                current_app.logger.exception("Verificarea de după ETL a eșuat")
                rezultat["avertisment"] = (
                    "Procedura s-a încheiat, dar verificarea este incompletă. "
                    "Apasă Compară pentru a reciti datele."
                )
            return rezultat
    finally:
        _etl_lock.release()


def stare(tip, pereche, dupa=False):
    sursa, destinatie = pereche["oltp"], pereche["dw"]
    if sursa is None and destinatie is None:
        return "sters" if dupa and tip == "plata" else "absent"
    if sursa is None:
        return "pastrat" if tip != "plata" else "stergere"
    if destinatie is None:
        return "inserare"
    return "identic" if sursa == destinatie else "actualizare"


def prezentare(date):
    if not date.get("initial"):
        return {}
    tip = date["tip"]
    initial = date["initial"]
    final = date.get("final")
    rezultat = stare(tip, final or initial, dupa=bool(final))
    # Pentru ștergeri, absența din ambele scheme confirmă dispariția din DW
    # numai dacă plata fusese prezentă exclusiv în depozit.
    if rezultat == "sters" and stare(tip, initial) != "stergere":
        rezultat = "absent"
    linii = []
    for camp in repo.SURSE[tip][2]:
        oltp = (initial["oltp"] or {}).get(camp)
        inainte = (initial["dw"] or {}).get(camp)
        dupa = (final["dw"] or {}).get(camp) if final else None
        linii.append({
            "nume": ETICHETE[camp], "oltp": oltp, "inainte": inainte, "dupa": dupa,
            "diferit": oltp != inainte,
            "modificat": bool(final) and inainte != dupa,
            "neconform": bool(final) and (final["oltp"] or {}).get(camp) != dupa,
        })
    return {
        "stare": rezultat, "linii": linii,
        "sursa_schimbata": bool(final) and initial["oltp"] != final["oltp"],
        "nr_randuri": sum(r[2] for r in date.get("totaluri", [])),
    }
