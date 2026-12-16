import re
from decimal import Decimal
from datetime import datetime, timedelta

from repositories import catalog_repo as repo
from repositories.lookups_repo import invalidate_lookups_cache
from services.date_utils import parse_timestamp


def numar(raw, eticheta, minim=1, maxim=9999999999):
    raw = (raw or "").strip()
    if not re.fullmatch(r"[0-9]{1,10}", raw) or not minim <= int(raw) <= maxim:
        raise ValueError(f"{eticheta} trebuie să fie un număr întreg între {minim} și {maxim}.")
    return int(raw)


def pret(raw, pozitiv=False):
    raw = (raw or "").strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", raw):
        raise ValueError("Introdu un preț nenegativ cu cel mult două zecimale.")
    if pozitiv and not Decimal(raw):
        raise ValueError("Prețul pachetului trebuie să fie pozitiv.")
    return Decimal(raw)


def text(raw, eticheta, limita):
    valoare = (raw or "").strip()
    if not 1 <= len(valoare) <= limita:
        raise ValueError(f"{eticheta} trebuie să conțină între 1 și {limita} caractere.")
    return valoare


def date_catalog(tip, form):
    den = text(form.get("denumire"), "Denumirea", 100)
    activ = numar(form.get("activ"), "Starea", 0, 1)
    if tip == "pachete":
        foto = numar(form.get("foto"), "Numărul de fotografii", 0, 999)
        video = numar(form.get("video"), "Numărul de materiale video", 0, 999)
        if foto + video == 0:
            raise ValueError("Pachetul trebuie să includă fotografii sau materiale video.")
        return dict(denumire_pachet=den, pret_baza=pret(form.get("pret"), True),
                    durata_min=numar(form.get("durata"), "Durata", 1, 1440),
                    nr_foto_incluse=foto, nr_video_incluse=video,
                    termen_livrare_zile=numar(form.get("termen"), "Termenul", 0, 99),
                    activ=activ)
    durata = form.get("durata")
    return dict(denumire_serviciu=den, descriere=text(form.get("descriere"), "Descrierea", 500),
                pret_unitar=pret(form.get("pret")), id_unitate=numar(form.get("unitate"), "Unitatea", 1, 99),
                durata_suplimentara_min=numar(durata, "Durata", 1, 1440) if durata else None,
                activ=activ)


def salveaza_catalog(tip, form):
    ident = numar(form.get("id"), "ID") if form.get("id") else None
    rezultat = repo.salveaza_catalog(tip, ident, date_catalog(tip, form))
    invalidate_lookups_cache()
    return rezultat


def sterge_catalog(tip, ident):
    repo.sterge_catalog(tip, ident)
    invalidate_lookups_cache()


def proiect(raw):
    return numar((raw or "").strip().upper().removeprefix("#P"), "ID-ul proiectului")


def asociaza(ident, form, editare):
    serviciu = numar(form.get("serviciu"), "ID-ul serviciului", 1, 9999)
    cantitate = numar(form.get("cantitate"), "Cantitatea", 1, 99)
    valoare = pret(form.get("pret")) if form.get("pret") else None
    if editare and valoare is None:
        raise ValueError("Completează prețul aplicat.")
    repo.asociaza(ident, serviciu, cantitate, valoare, editare)


def date_factura(form):
    serie = text(form.get("serie"), "Seria", 15).upper()
    if len(serie) > 15:
        raise ValueError("Seria poate avea cel mult 15 caractere.")
    emitere = parse_timestamp(form.get("emitere"))
    scadenta = parse_timestamp(form.get("scadenta"))
    if not emitere or not scadenta or scadenta < emitere:
        raise ValueError("Completează ambele date. Scadența nu poate preceda emiterea.")
    return dict(serie=serie, emitere=emitere, scadenta=scadenta)


def detalii(ident):
    date = repo.detalii(ident)
    acum = datetime.now().replace(second=0, microsecond=0)
    date.update(azi=acum, termen=acum + timedelta(days=14))
    return date
