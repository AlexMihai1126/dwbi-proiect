from secrets import compare_digest, token_urlsafe

import oracledb
from flask import (
    Blueprint, current_app, flash, redirect, render_template, request, session, url_for,
)

from services import propagare_service as service

propagare_bp = Blueprint("propagare", __name__, url_prefix="/propagare")


def _eroare_oracle(exc):
    current_app.logger.exception("Eroare Oracle în modulul de propagare")
    cod = getattr(exc.args[0], "full_code", "Oracle")
    flash(f"Nu s-a putut încheia operația ({cod}). Verifică legătura cu DW și datele din cele două scheme.", "error")


@propagare_bp.get("")
def index():
    tip = request.args.get("tip", "plata")
    ident = request.args.get("id")
    date = {}
    try:
        if tip not in service.TIPURI:
            raise ValueError("Tipul înregistrării nu este valid.")
        cauta = request.args.get("cauta") == "1"
        if ident is not None and not cauta:
            tip, ident = service.selectie(tip, ident)
        else:
            ident = None

        # Afișăm comparația salvată la POST numai la întoarcerea din acea rulare.
        ultima = session.get("ultima_propagare")
        if (ultima and request.args.get("rezultat") == ultima["cheie"]
                and (tip, ident) == (ultima["tip"], ultima["ident"])):
            date = ultima
        else:
            date = service.compara(tip, ident, cauta)
    except ValueError as exc:
        flash(str(exc), "error")
    except oracledb.Error as exc:
        _eroare_oracle(exc)

    raspuns = current_app.make_response(render_template(
        "index.html", tab="propagare", tipuri=service.TIPURI,
        tip=tip if tip in service.TIPURI else "plata",
        ident=date.get("ident", ident), date=date, **service.prezentare(date),
        token=session.setdefault("token_propagare", token_urlsafe(24)),
    ))
    raspuns.headers["Cache-Control"] = "no-store"
    return raspuns


@propagare_bp.post("")
def executa():
    token = request.form.get("token", "")
    if not token.isascii() or not token or not compare_digest(
        token, session.get("token_propagare", "")
    ):
        flash("Formularul a expirat. Verifică datele și reîncearcă.", "error")
        return redirect(url_for("propagare.index"), code=303)

    try:
        tip, ident = service.selectie(request.form.get("tip"), request.form.get("id"))
        session.pop("token_propagare", None)
        date = service.propaga(tip, ident)
        date["cheie"] = token_urlsafe(12)
        session["ultima_propagare"] = date
        return redirect(url_for(
            "propagare.index", tip=tip, id=ident, rezultat=date["cheie"]
        ), code=303)
    except ValueError as exc:
        flash(str(exc), "error")
    except oracledb.Error as exc:
        _eroare_oracle(exc)
    return redirect(url_for("propagare.index"), code=303)
