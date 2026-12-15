import os
from secrets import token_hex
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or token_hex(32)
    OLTP_USER = os.getenv("OLTP_USER", "OLTP_ADMIN")
    OLTP_PASSWORD = os.getenv("OLTP_PASSWORD")
    OLTP_DSN = os.getenv("OLTP_DSN", "localhost/FREEPDB1")

    DW_USER = os.getenv("DW_USER", "DW_ADMIN")
    DW_PASSWORD = os.getenv("DW_PASSWORD")
    DW_DSN = os.getenv("DW_DSN", OLTP_DSN)
