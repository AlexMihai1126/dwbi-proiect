import re
from decimal import Decimal, InvalidOperation

from repositories import plata_repo
from services.date_utils import parse_timestamp


def get_plati_paginated(
    page: int = 1,
    per_page: int = 15,
    id_filter: int | None = None,
) -> tuple[list[dict], bool]:
    return plata_repo.list_plati_paginated(
        page=page,
        per_page=per_page,
        id_filter=id_filter,
    )


def get_plati(limit: int = 15) -> list[dict]:
    rows, _ = get_plati_paginated(page=1, per_page=limit)
    return rows


def referinta(text):
    val = (text or "").strip()
    if re.fullmatch(r"#?P[1-9][0-9]{0,9}", val, re.I):
        return int(val.upper().split("P")[1]), None
    if re.fullmatch(r"#?[1-9][0-9]{0,9}", val):
        return None, int(val.lstrip("#"))
    raise ValueError("Selectează factura sau proiectul din rezultatele căutării.")


def suma_plata(text):
    try:
        suma = Decimal((text or "").strip().replace(",", "."))
    except InvalidOperation:
        raise ValueError("Introdu suma în lei.") from None
    if not suma.is_finite() or not 0 < suma <= Decimal("99999999.99") or suma.as_tuple().exponent < -2:
        raise ValueError("Suma trebuie să fie pozitivă și să aibă cel mult două zecimale.")
    return suma


def save_plata(form_data: dict) -> tuple[str, int]:
    id_plata = int(form_data["id_plata"]) if form_data.get("id_plata") else None
    proiect, factura = referinta(form_data.get("proiect_factura_input") or form_data.get("id_factura"))
    data = parse_timestamp(form_data.get("data_plata"))
    if not data:
        raise ValueError("Completează data plății.")
    # DIM_TIMP pornește la 01.01.2020, iar PKG_ETL adaugă doar zile ulterioare.
    if data.year < 2020:
        raise ValueError("Alege o dată începând cu 01.01.2020. Calendarul DW nu include zile anterioare.")
    if not form_data.get("id_metoda_plata") or not form_data.get("id_status_plata"):
        raise ValueError("Completează metoda și statusul plății.")
    payload = {
        "data_plata": data,
        "suma": suma_plata(form_data.get("suma")),
        "id_metoda_plata": int(form_data["id_metoda_plata"]),
        "id_status_plata": int(form_data["id_status_plata"]),
        "referinta_tranzactie": (form_data.get("referinta_tranzactie") or "").strip() or None,
        "observatii": (form_data.get("observatii") or "").strip() or None,
    }
    acord = form_data.get("acord_factura") == "1"
    plata, factura = plata_repo.salveaza_plata(id_plata, proiect, factura, acord, payload)
    actiune = "actualizată" if id_plata else "înregistrată"
    return f"Plata #{plata} a fost {actiune} pe factura #{factura}.", plata


def remove_plata(id_plata: int) -> str:
    plata_repo.delete_plata(id_plata)
    return f"Plata #{id_plata} a fost ștearsă."
