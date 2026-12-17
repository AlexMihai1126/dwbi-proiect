import os
from datetime import date
from dataclasses import dataclass
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

FISIER_SIRUTA = DATA_DIR / "SIRUTA.xls"

ORACLE_USER = os.getenv("ORACLE_USER", "oltp_admin")
ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD")
CONN_STR = os.getenv("ORACLE_DB", "localhost:1521/ORCLPDB1")

RNG_SEED = 42
FAKER_LOCALE = "ro_RO"

DATA_START: date = date(2020, 1, 1)
DATA_FINAL: date = date(2026, 12, 31)

NR_LINII_INSERT = 5000

PROCENT_PF = 0.75
PROCENT_PJ = 0.25


@dataclass(frozen=True)
class Profil:
    nr_clienti: int
    nr_proiecte: int
    nr_locatii: int


LISTA_PROFILURI = {
    "TEST": Profil(
        nr_clienti=100,
        nr_proiecte=1000,
        nr_locatii=50
    ),
    "DEV": Profil(
        nr_clienti=5000,
        nr_proiecte=50000,
        nr_locatii=250
    ),
    "FULL": Profil(
        nr_clienti=50000,
        nr_proiecte=500000,
        nr_locatii=1000
    )
}

ACTIVE_PROFILE = "FULL"
PROFIL_SELECTAT = LISTA_PROFILURI[ACTIVE_PROFILE]