from secrets import compare_digest, token_hex

import oracledb
from flask import (Blueprint, current_app, flash, jsonify, redirect, render_template,
                   request, session, url_for)

from repositories import catalog_repo, factura_repo
from services import catalog_service as service

catalog_bp = Blueprint("catalog", __name__)


@catalog_bp.before_request
def token_formular():
    if request.method == "POST":
        token = request.form.get("token", "")
        if not token or not token.isascii() or not compare_digest(token, session.get("token_catalog", "")):
            return jsonify(eroare="Reîncarcă pagina înainte de salvare."), 400
    else:
        session.setdefault("token_catalog", token_hex(24))


def eroare(exc):
    if isinstance(exc, ValueError):
        return str(exc)
    cod = getattr(exc.args[0], "code", 0)
    mesaje = {
        1: "Seria sau proiectul are deja o factură." if request.endpoint == "catalog.factura"
           else "Înregistrarea există deja. Verifică serviciile asociate.",
        2292: "Înregistrarea este deja folosită. Poți să o dezactivezi în loc să o ștergi.",
        2291: "Una dintre opțiunile alese nu mai există.",
        1438: "Valoarea depășește limita permisă în baza de date.",
        2290: "Verifică valorile introduse și datele calendaristice.",
    }
    if cod not in mesaje:
        current_app.logger.exception("Operația din catalog a eșuat")
    return mesaje.get(cod, "Nu am putut finaliza operația. Verifică legătura cu Oracle.")


def executa(operatie, destinatie):
    ajax = request.accept_mimetypes.best == "application/json"
    try:
        mesaj = operatie()
        flash(mesaj, "success")
    except (ValueError, oracledb.Error) as exc:
        mesaj = eroare(exc)
        if ajax:
            return jsonify(eroare=mesaj), 400
        flash(mesaj, "error")
    return jsonify(destinatie=destinatie) if ajax else redirect(destinatie, code=303)


@catalog_bp.get("/<any(pachete,servicii):tip>")
def catalog(tip):
    q = request.args.get("q", "").strip()[:100]
    edit = request.args.get("edit", type=int)
    try:
        date = catalog_repo.catalog(tip, q, edit)
    except (ValueError, oracledb.Error) as exc:
        flash(eroare(exc), "error")
        if edit:
            return redirect(url_for("catalog.catalog", tip=tip))
        date = dict(lista=[], ales={}, unitati=[])
    return render_template("index.html", tab=tip, q=q, **date)


@catalog_bp.post("/<any(pachete,servicii):tip>/save")
def salveaza(tip):
    def operatie():
        ident = service.salveaza_catalog(tip, request.form)
        nume = "Pachetul" if tip == "pachete" else "Serviciul"
        return f"{nume} #{ident} a fost salvat."
    return executa(operatie, url_for("catalog.catalog", tip=tip))


@catalog_bp.post("/<any(pachete,servicii):tip>/delete/<int:ident>")
def sterge(tip, ident):
    def operatie():
        service.sterge_catalog(tip, ident)
        return f"Înregistrarea #{ident} a fost ștearsă."
    return executa(operatie, url_for("catalog.catalog", tip=tip))


@catalog_bp.get("/facturi")
def facturi():
    q = request.args.get("q", "").strip()[:30]
    pagina = max(1, request.args.get("pagina", 1, type=int))
    try:
        if "proiect" in request.args:
            return redirect(url_for("catalog.detalii", ident=service.proiect(request.args["proiect"])))
        lista, continuare = factura_repo.lista(q, pagina)
    except (ValueError, oracledb.Error) as exc:
        flash(eroare(exc), "error")
        lista, continuare = [], False
    return render_template("index.html", tab="facturi", q=q, pagina=pagina,
                           lista=lista, continuare=continuare)


@catalog_bp.get("/facturi/proiect/<int:ident>")
def detalii(ident):
    try:
        date = service.detalii(ident)
    except (ValueError, oracledb.Error) as exc:
        flash(eroare(exc), "error")
        return redirect(url_for("catalog.facturi"))
    return render_template("index.html", tab="facturi", **date)


@catalog_bp.post("/facturi/proiect/<int:ident>/servicii/<any(adauga,editare,elimina):actiune>")
def servicii(ident, actiune):
    def operatie():
        if actiune == "elimina":
            catalog_repo.elimina(ident, service.numar(request.form.get("serviciu"), "Serviciul"))
            return "Serviciul a fost eliminat din proiect."
        service.asociaza(ident, request.form, actiune == "editare")
        return "Serviciile proiectului au fost actualizate."
    return executa(operatie, url_for("catalog.detalii", ident=ident))


@catalog_bp.post("/facturi/proiect/<int:ident>/<any(emitere,editare,trimitere,anulare,sterge):actiune>")
def factura(ident, actiune):
    def operatie():
        date = service.date_factura(request.form) if actiune in ("emitere", "editare") else None
        if actiune == "emitere":
            afisat = service.pret(request.form.get("total_afisat"), True)
            factura_repo.emite(ident, date, request.form.get("stare") == "Trimisa", afisat)
            return "Factura a fost emisă."
        factura_repo.modifica(ident, service.numar(request.form.get("factura"), "Factura"), actiune, date)
        return {"editare": "Factura a fost actualizată.", "trimitere": "Factura a fost marcată ca trimisă.",
                "anulare": "Factura a fost anulată.", "sterge": "Factura a fost ștearsă."}[actiune]
    return executa(operatie, url_for("catalog.detalii", ident=ident))
