from repositories import client_repo


def get_clienti_paginated(
    page: int = 1,
    per_page: int = 15,
    id_filter: int | None = None,
) -> tuple[list[dict], bool]:
    return client_repo.list_clienti_paginated(
        page=page,
        per_page=per_page,
        id_filter=id_filter,
    )


def get_clienti(limit: int = 15) -> list[dict]:
    rows, _ = get_clienti_paginated(page=1, per_page=limit)
    return rows


def save_client(form_data: dict) -> str:
    id_client_raw = form_data.get("id_client")
    id_client = int(id_client_raw) if id_client_raw else None

    nume = (form_data.get("nume") or "").strip()
    email = (form_data.get("email") or "").strip()
    telefon = (form_data.get("telefon") or "").strip()
    tip_client = (form_data.get("tip_client") or "").strip()
    id_grad_raw = form_data.get("id_grad_loialitate")

    if not nume or not email or not telefon or tip_client not in ("PF", "PJ") or not id_grad_raw:
        raise ValueError(
            "Completează câmpurile obligatorii: Nume, Email, Telefon, Tip Client (PF/PJ) și Grad Loialitate."
        )

    payload = {
        "nume": nume,
        "email": email,
        "telefon": telefon,
        "tip_client": tip_client,
        "id_grad_loialitate": int(id_grad_raw),
        "cui": (form_data.get("cui") or "").strip() or None,
        "adresa": (form_data.get("adresa") or "").strip() or None,
        "observatii": (form_data.get("observatii") or "").strip() or None,
    }

    if id_client:
        client_repo.update_client(id_client, payload)
        return f"Clientul #{id_client} a fost actualizat."

    client_repo.insert_client(payload)
    return "Client nou adăugat în OLTP."


def remove_client(id_client: int) -> str:
    client_repo.delete_client(id_client)
    return f"Clientul #{id_client} a fost șters."
