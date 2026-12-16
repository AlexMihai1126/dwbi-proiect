import re
from repositories import proiect_repo, client_repo
from repositories.lookups_repo import create_locatie_if_new
from services.date_utils import parse_timestamp


def get_proiecte_paginated(
    page: int = 1,
    per_page: int = 15,
    id_filter: int | None = None,
) -> tuple[list[dict], bool]:
    return proiect_repo.list_proiecte_paginated(
        page=page,
        per_page=per_page,
        id_filter=id_filter,
    )


def get_proiecte(limit: int = 15) -> list[dict]:
    rows, _ = get_proiecte_paginated(page=1, per_page=limit)
    return rows


def _resolve_client_id(raw_value: str) -> int:
    val = (raw_value or "").strip()
    if not val:
        raise ValueError("Selectează sau introdu un client existent.")

    match = re.match(r"^#(\d+)\b", val)
    if match:
        id_client = int(match.group(1))
    elif val.isdigit():
        id_client = int(val)
    else:
        raise ValueError("Alege un client existent din sugestii (#ID - Nume) sau introdu ID-ul numeric.")

    if not client_repo.client_exists(id_client):
        raise ValueError(f"Clientul #{id_client} nu există în baza de date.")
    return id_client


def _resolve_locatie_id(cur, raw_value: str) -> int | None:
    val = (raw_value or "").strip()
    if not val:
        return None

    match = re.match(r"^#(\d+)\b", val)
    if match:
        return int(match.group(1))
    if val.isdigit():
        return int(val)
    if val.startswith("#"):
        raise ValueError("Alege o locație din listă sau verifică ID-ul introdus.")
    return create_locatie_if_new(cur, val)


def save_proiect(form_data: dict) -> tuple[str, int]:
    id_proiect_raw = form_data.get("id_proiect")
    id_proiect = int(id_proiect_raw) if id_proiect_raw else None

    id_client = _resolve_client_id(form_data.get("client_input") or "")
    id_pachet_raw = form_data.get("id_pachet")
    id_status_raw = form_data.get("id_status_proiect")

    if not id_pachet_raw or not id_status_raw:
        raise ValueError("Selectează pachetul și statusul producției.")


    payload = {
        "id_client": id_client,
        "id_pachet": int(id_pachet_raw),
        "data_proiect": parse_timestamp(form_data.get("data_proiect")),
        "id_status_proiect": int(id_status_raw),
        "data_livrare": parse_timestamp(form_data.get("data_livrare")),
        "observatii": (form_data.get("observatii") or "").strip() or None,
    }

    if payload["data_proiect"] and payload["data_livrare"] and payload["data_livrare"] < payload["data_proiect"]:
        raise ValueError("Livrarea nu poate fi anterioară datei proiectului.")
    with proiect_repo.oltp_cursor(autocommit=True) as (_, cur):
        proiect_repo.verifica_pachet(cur, id_proiect, payload["id_pachet"])
        payload["id_locatie"] = _resolve_locatie_id(cur, form_data.get("locatie_input") or "")
        if id_proiect:
            proiect_repo.update_proiect(cur, id_proiect, payload)
            return f"Producția media #{id_proiect} a fost actualizată.", id_proiect
        nou = proiect_repo.insert_proiect(cur, payload)
        return f"Producția media #{nou} a fost înregistrată.", nou


def remove_proiect(id_proiect: int) -> str:
    proiect_repo.delete_proiect(id_proiect)
    return f"Producția media #{id_proiect} a fost ștearsă."
