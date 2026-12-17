import oracledb

from getpass import getpass
from tqdm import tqdm

from collections import Counter

import config


def conectare_db():
    parola = config.ORACLE_PASSWORD

    if not parola:
        parola = getpass("parola DB: ")

    conn = oracledb.connect(
        user=config.ORACLE_USER,
        password=parola,
        dsn=config.CONN_STR
    )

    conn.autocommit = False

    return conn


def inserare(
    conn,
    sql,
    randuri,
    desc="inserare date",
    dimensiune=config.NR_LINII_INSERT
):
    if not randuri:
        return

    with conn.cursor() as cursor:
        with tqdm(
            total=len(randuri),
            desc=desc,
            unit="rows"
        ) as progress:

            for start in range(0, len(randuri), dimensiune):
                batch = randuri[start:start + dimensiune]

                cursor.executemany(sql, batch)

                progress.update(len(batch))


def validare_sau_inserare(
    conn,
    tabel,
    q_select,
    q_insert,
    randuri
):
    with conn.cursor() as cursor:
        cursor.execute(q_select)
        existent = cursor.fetchall()

    if not existent:
        inserare(
            conn,
            q_insert,
            randuri,
            desc=tabel.upper()
        )
        return

    if Counter(existent) == Counter(randuri):
        print(f"{tabel.upper()}: contine deja date")
        return

    raise ValueError(
        f"{tabel.upper()} contine alte date. ")