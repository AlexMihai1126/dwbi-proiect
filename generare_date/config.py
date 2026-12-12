import os
from datetime import date
from dataclasses import dataclass
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

GEOGRAPHY_FILE = DATA_DIR / "SIRUTA.xls"

# Oracle connection
DB_USER = os.getenv("ORACLE_USER", "oltp_admin")
DB_PASSWORD = os.getenv("ORACLE_PASSWORD")
DB_DSN = os.getenv("ORACLE_DSN", "localhost:1522/ORCLPDB1")

# Generation settings
RANDOM_SEED = 42
FAKER_LOCALE = "ro_RO"

START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 12, 31)

BATCH_SIZE = 5000

# Client distribution
PF_RATIO = 0.75
PJ_RATIO = 0.25


@dataclass(frozen=True)
class GenerationProfile:
    clients: int
    projects: int
    locations: int


PROFILES = {
    "TEST": GenerationProfile(
        clients=100,
        projects=1000,
        locations=50
    ),
    "DEVELOPMENT": GenerationProfile(
        clients=5000,
        projects=50000,
        locations=250
    ),
    "FULL": GenerationProfile(
        clients=50000,
        projects=500000,
        locations=1000
    )
}

ACTIVE_PROFILE = "FULL"
PROFILE = PROFILES[ACTIVE_PROFILE]