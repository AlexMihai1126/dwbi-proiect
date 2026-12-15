import oracledb
from flask import Blueprint, current_app, flash, make_response, render_template, request

from services import rapoarte_service as service

rapoarte_bp = Blueprint("rapoarte", __name__, url_prefix="/rapoarte")


@rapoarte_bp.get("")
def index():
    date = {}
    try:
        date = service.raport(request.args)
    except ValueError as exc:
        flash(str(exc), "error")
    except oracledb.Error as exc:
        current_app.logger.exception("Citirea raportului din DW a eșuat")
        cod = getattr(exc.args[0], "full_code", "Oracle")
        flash(f"Raportul nu a putut fi încărcat ({cod}). Verifică legătura cu DW.", "error")

    raspuns = make_response(render_template(
        "index.html", tab="rapoarte", rapoarte=service.RAPOARTE, **date
    ))
    raspuns.headers["Cache-Control"] = "no-store"
    return raspuns
