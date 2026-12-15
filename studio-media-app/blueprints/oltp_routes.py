from datetime import datetime

import oracledb
from flask import Blueprint, current_app, render_template, request, redirect, url_for, flash
from repositories.client_repo import search_clienti
from repositories.lookups_repo import get_all_lookups, invalidate_lookups_cache
from services import client_service, proiect_service, plata_service
from flask import jsonify
from repositories.lookups_repo import search_locatii
from repositories.plata_repo import search_proiecte_facturi

oltp_bp = Blueprint("oltp", __name__)
PER_PAGE = 15

TAB_CONFIG = {
    "client": {
        "fetcher": client_service.get_clienti_paginated,
        "rows_key": "clienti_rows",
    },
    "proiect": {
        "fetcher": proiect_service.get_proiecte_paginated,
        "rows_key": "proiecte_rows",
    },
    "plata": {
        "fetcher": plata_service.get_plati_paginated,
        "rows_key": "plati_rows",
    },
}


def _mesaj_eroare(exc, tab):
    if isinstance(exc, ValueError):
        return str(exc)
    if isinstance(exc, oracledb.Error):
        cod = getattr(exc.args[0], "code", 0)
        if cod == 2292:
            if tab == "proiect":
                return "Proiectul are deja factură sau servicii asociate și nu poate fi șters."
            return "Clientul are proiecte asociate și nu poate fi șters."
        mesaje = {
            1: "Înregistrarea există deja. Verifică datele și reîncearcă.",
            2291: "Una dintre înregistrările selectate nu mai există. Verifică selecția.",
            12899: "Unul dintre textele introduse este prea lung.",
            20005: "Plata nu mai există.",
            20006: "Statusul unei plăți eșuate sau rambursate nu mai poate fi schimbat.",
            20007: "Plățile confirmate ar depăși totalul facturii.",
            20008: "Această schimbare de status nu este permisă.",
        }
        if cod in mesaje:
            return mesaje[cod]
    current_app.logger.exception("Operația OLTP a eșuat")
    return "Operația nu a putut fi efectuată. Verifică datele și conexiunea la Oracle."


def _run_action(action_fn, tab: str, refresh_lookups: bool = False):
    raspuns_json = request.accept_mimetypes.best == "application/json"
    ident = None
    try:
        rezultat = action_fn()
        if isinstance(rezultat, tuple):
            msg, ident = rezultat
        else:
            msg = rezultat
        if refresh_lookups:
            invalidate_lookups_cache()
        flash(msg, "success")
    except Exception as exc:
        mesaj = _mesaj_eroare(exc, tab)
        if raspuns_json:
            return jsonify(eroare=mesaj), 400
        flash(mesaj, "error")
    destinatie = url_for("oltp.index", tab=tab, id_filter=ident)
    if raspuns_json:
        return jsonify(destinatie=destinatie)
    return redirect(destinatie)


@oltp_bp.get("/")
def index():
    tab = request.args.get("tab", "client")
    if tab not in TAB_CONFIG:
        tab = "client"

    page = max(1, request.args.get("page", 1, type=int) or 1)
    id_filter = request.args.get("id_filter", type=int)

    lookups = {}
    rows = []
    has_next = False

    try:
        lookups = get_all_lookups()
        rows, has_next = TAB_CONFIG[tab]["fetcher"](
            page=page, per_page=PER_PAGE, id_filter=id_filter
        )
    except Exception as exc:
        flash(f"Eroare la citirea datelor din OLTP_ADMIN: {exc}", "error")

    context = {
        "tab": tab,
        "page": page,
        "has_next": has_next,
        "id_filter": id_filter,
        "lookups": lookups,
        "clienti_rows": [],
        "proiecte_rows": [],
        "plati_rows": [],
        "proiect_selectat": request.args.get("proiect", type=int),
        "acum": datetime.now().strftime("%Y-%m-%dT%H:%M"),
    }
    context[TAB_CONFIG[tab]["rows_key"]] = rows
    return render_template("index.html", **context)


@oltp_bp.get("/api/clienti")
def api_clienti():
    q = (request.args.get("q") or "").strip().lstrip("#")
    return jsonify(search_clienti(q))


@oltp_bp.get("/api/locatii")
def api_locatii():
    q = (request.args.get("q") or "").strip()
    try:
        items = search_locatii(q.lstrip("#"))
        return jsonify(items)
    except Exception:
        return jsonify([]), 500

@oltp_bp.post("/client/save")
def save_client():
    return _run_action(lambda: client_service.save_client(request.form), "client", refresh_lookups=True)


@oltp_bp.post("/client/delete/<int:id_client>")
def delete_client(id_client: int):
    return _run_action(lambda: client_service.remove_client(id_client), "client", refresh_lookups=True)


@oltp_bp.post("/proiect/save")
def save_proiect():
    return _run_action(lambda: proiect_service.save_proiect(request.form), "proiect", refresh_lookups=True)


@oltp_bp.post("/proiect/delete/<int:id_proiect>")
def delete_proiect(id_proiect: int):
    return _run_action(lambda: proiect_service.remove_proiect(id_proiect), "proiect")


@oltp_bp.post("/plata/save")
def save_plata():
    return _run_action(lambda: plata_service.save_plata(request.form), "plata")

@oltp_bp.get("/api/proiecte-facturi")
def api_proiecte_facturi():
    q = (request.args.get("q") or "").strip()
    try:
        return jsonify(search_proiecte_facturi(q))
    except Exception:
        return jsonify([]), 500

@oltp_bp.post("/plata/delete/<int:id_plata>")
def delete_plata(id_plata: int):
    return _run_action(lambda: plata_service.remove_plata(id_plata), "plata")
