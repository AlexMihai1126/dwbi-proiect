from contextlib import contextmanager
from flask import current_app, g
import oracledb
from config import Config


def get_oltp_conn():
    if "oltp_conn" not in g:
        g.oltp_conn = oracledb.connect(
            user=Config.OLTP_USER,
            password=Config.OLTP_PASSWORD,
            dsn=Config.OLTP_DSN,
        )
    return g.oltp_conn


def close_oltp_conn(error=None):
    conn = g.pop("oltp_conn", None)
    if conn is not None:
        try:
            if error:
                conn.rollback()
            conn.close()
        except Exception:
            pass


@contextmanager
def oltp_cursor(autocommit: bool = False):
    conn = get_oltp_conn()
    cur = conn.cursor()
    try:
        yield conn, cur
        if autocommit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


@contextmanager
def dw_cursor():
    # DW_ADMIN are acces de citire la OLTP_ADMIN și execută pachetul ETL.
    config = current_app.config
    if not config.get("DW_PASSWORD"):
        raise ValueError("Configurează DW_PASSWORD în fișierul local .env.")
    with oracledb.connect(
        user=config["DW_USER"],
        password=config["DW_PASSWORD"],
        dsn=config["DW_DSN"],
    ) as conn, conn.cursor() as cur:
        yield cur
