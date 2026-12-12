import oracledb

from getpass import getpass
from tqdm import tqdm

from collections import Counter

import config


def connect():
    password = config.DB_PASSWORD

    if not password:
        password = getpass("Oracle password: ")

    connection = oracledb.connect(
        user=config.DB_USER,
        password=password,
        dsn=config.DB_DSN
    )

    connection.autocommit = False

    return connection


def insert_batch(
    connection,
    sql,
    rows,
    description="Inserting data",
    batch_size=config.BATCH_SIZE
):
    if not rows:
        return

    with connection.cursor() as cursor:
        with tqdm(
            total=len(rows),
            desc=description,
            unit="rows"
        ) as progress:

            for start in range(0, len(rows), batch_size):
                batch = rows[start:start + batch_size]

                cursor.executemany(sql, batch)

                progress.update(len(batch))


def insert_or_validate(
    connection,
    table,
    select_sql,
    insert_sql,
    rows
):
    with connection.cursor() as cursor:
        cursor.execute(select_sql)
        existing = cursor.fetchall()

    if not existing:
        insert_batch(
            connection,
            insert_sql,
            rows,
            description=table.upper()
        )
        return

    if Counter(existing) == Counter(rows):
        print(f"{table.upper()}: already populated")
        return

    raise ValueError(
        f"{table.upper()} contains different data. "
        "Reset the existing dataset before generating again."
    )
