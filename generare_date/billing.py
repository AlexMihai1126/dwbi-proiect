import random

from datetime import datetime, timedelta, time

import config

from database import insert_batch, insert_or_validate


INVOICE_PROBABILITIES = {
    "Finalizat": 0.99,
    "In editare": 0.95,
    "In desfasurare": 0.90,
    "Programat": 0.65,
    "Nou": 0.00,
    "Anulat": 0.30
}


# Emisa, Trimisa, Partial, Platita
INVOICE_STATUS_WEIGHTS = {
    "Finalizat":       [1, 5, 10, 84],
    "In editare":      [3, 7, 45, 45],
    "In desfasurare":  [5, 15, 60, 20],
    "Programat":      [10, 25, 55, 10]
}


PAYMENT_METHOD_WEIGHTS = {
    "PF": {
        "Card": 40,
        "Transfer bancar": 20,
        "Cash": 20,
        "Revolut": 18,
        "PayPal": 2
    },
    "PJ": {
        "Card": 10,
        "Transfer bancar": 80,
        "Cash": 5,
        "Revolut": 4,
        "PayPal": 1
    }
}

def generate_invoice_dates(rng, project_date, client_type):

    reference = config.END_DATE

    issue_day = project_date.date() - timedelta(
        days=rng.randint(0, 30)
    )

    issue_day = max(
        config.START_DATE,
        min(issue_day, reference)
    )

    issue_date = datetime.combine(
        issue_day,
        time(9, 0)
    )

    payment_deadline = 14 if client_type == "PF" else 30

    due_date = issue_date + timedelta(
        days=payment_deadline
    )

    return issue_date, due_date


def select_invoice_status(rng, project_status):

    if project_status == "Anulat":
        return "Anulata"

    return rng.choices(
        ["Emisa", "Trimisa", "Partial", "Platita"],
        weights=INVOICE_STATUS_WEIGHTS[project_status],
        k=1
    )[0]

def split_amount(rng, total_cents, count):

    if total_cents <= 0:
        return []

    count = min(count, total_cents)

    if count == 1:
        return [total_cents]

    split_points = sorted(
        rng.sample(
            range(1, total_cents),
            count - 1
        )
    )

    points = [0] + split_points + [total_cents]

    return [
        points[i + 1] - points[i]
        for i in range(len(points) - 1)
    ]

def generate_payment_date(rng, issue_date, recent=False):

    reference = config.END_DATE

    if recent:
        start = max(
            issue_date.date(),
            reference - timedelta(days=7)
        )
        end = reference

    else:
        start = issue_date.date()

        end = min(
            reference,
            start + timedelta(days=90)
        )

    payment_day = start + timedelta(
        days=rng.randint(0, (end - start).days)
    )

    return datetime.combine(
        payment_day,
        time(
            hour=rng.randint(10, 20),
            minute=rng.randint(0, 59)
        )
    )


def select_payment_method(rng, client_type):

    weights = PAYMENT_METHOD_WEIGHTS[client_type]

    return rng.choices(
        list(weights.keys()),
        weights=list(weights.values()),
        k=1
    )[0]

def generate_payments(
    rng,
    series,
    total_cents,
    invoice_status,
    issue_date,
    client_type,
    payment_statuses,
    payment_methods
):

    if invoice_status in ("Emisa", "Anulata"):
        return []

    transactions = []

    # Determine confirmed payment amount
    if invoice_status == "Platita":
        confirmed_total = total_cents

    elif invoice_status == "Partial":
        confirmed_total = (
            total_cents * rng.randint(20, 80) // 100
        )

    else:
        confirmed_total = 0

    # Generate confirmed installments
    if confirmed_total > 0:

        installments = rng.choices(
            [1, 2, 3],
            weights=[25, 50, 25],
            k=1
        )[0]

        amounts = split_amount(
            rng,
            confirmed_total,
            installments
        )

        for amount in amounts:

            transactions.append((
                generate_payment_date(rng, issue_date),
                amount,
                "Confirmata",
                None
            ))

    # Failed payment attempts
    if rng.random() < 0.18:

        amount = total_cents * rng.randint(20, 100) // 100

        transactions.append((
            generate_payment_date(rng, issue_date),
            amount,
            "Esuata",
            "Tranzactie esuata"
        ))

    # Refunded payments
    if rng.random() < 0.06:

        amount = total_cents * rng.randint(20, 100) // 100

        transactions.append((
            generate_payment_date(rng, issue_date),
            amount,
            "Rambursata",
            "Tranzactie rambursata"
        ))

    # Pending payments for recent invoices
    invoice_age = (
        config.END_DATE - issue_date.date()
    ).days

    outstanding = total_cents - confirmed_total

    if (
        outstanding > 0
        and invoice_age <= 30
        and rng.random() < 0.35
    ):

        status = rng.choices(
            ["Initiata", "In asteptare"],
            weights=[30, 70],
            k=1
        )[0]

        transactions.append((
            generate_payment_date(
                rng,
                issue_date,
                recent=True
            ),
            outstanding,
            status,
            None
        ))

    # Sort transactions chronologically
    transactions.sort(key=lambda t: t[0])

    payments = []

    for index, transaction in enumerate(
        transactions,
        start=1
    ):

        payment_date, amount, status, notes = transaction

        method = select_payment_method(
            rng,
            client_type
        )

        reference = f"GEN-{series}-{index:03d}"

        payments.append((
            series,
            payment_date,
            amount,
            payment_methods[method],
            reference,
            payment_statuses[status],
            notes
        ))

    return payments

def generate_billing(connection):

    rng = random.Random(config.RANDOM_SEED)

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT denumire_status_factura,
                   id_status_factura
            FROM status_factura
        """)

        invoice_statuses = dict(cursor.fetchall())

        cursor.execute("""
            SELECT denumire_status_plata,
                   id_status_plata
            FROM status_plata
        """)

        payment_statuses = dict(cursor.fetchall())

        cursor.execute("""
            SELECT denumire_metoda_plata,
                   id_metoda_plata
            FROM metoda_plata
        """)

        payment_methods = dict(cursor.fetchall())

        cursor.execute("""
            SELECT pm.id_proiect,
                   pm.data_proiect,
                   s.denumire_status_proiect,
                   c.tip_client,
                   CAST(
                       (
                           p.pret_baza +
                           NVL(
                               SUM(
                                   sp.cantitate *
                                   sp.pret_aplicat
                               ),
                               0
                           )
                       ) * 100
                       AS NUMBER(12,0)
                   ) AS total_cents
            FROM proiect_media pm
            JOIN pachet p
                ON pm.id_pachet = p.id_pachet
            JOIN client c
                ON pm.id_client = c.id_client
            JOIN status_proiect s
                ON pm.id_status_proiect = s.id_status_proiect
            LEFT JOIN serviciu_proiect sp
                ON pm.id_proiect = sp.id_proiect
            GROUP BY
                pm.id_proiect,
                pm.data_proiect,
                s.denumire_status_proiect,
                c.tip_client,
                p.pret_baza
            ORDER BY pm.id_proiect
        """)

        projects = cursor.fetchall()

    if not projects:
        raise ValueError("No projects available for billing.")

    invoices = []
    payments = []

    for project in projects:

        (
            project_id,
            project_date,
            project_status,
            client_type,
            total_cents
        ) = project

        probability = INVOICE_PROBABILITIES[project_status]

        if rng.random() >= probability:
            continue

        total_cents = int(total_cents)

        issue_date, due_date = generate_invoice_dates(
            rng,
            project_date,
            client_type
        )

        invoice_status = select_invoice_status(
            rng,
            project_status
        )

        # Exactly 15 characters
        series = f"F{issue_date.year}{project_id:010d}"

        invoices.append((
            project_id,
            series,
            issue_date,
            due_date,
            total_cents,
            invoice_statuses[invoice_status]
        ))

        invoice_payments = generate_payments(
            rng,
            series,
            total_cents,
            invoice_status,
            issue_date,
            client_type,
            payment_statuses,
            payment_methods
        )

        payments.extend(invoice_payments)

    return invoices, payments, invoice_statuses

INVOICE_SELECT_SQL = """
    SELECT id_proiect,
           serie,
           data_emitere,
           data_scadenta,
           CAST(total * 100 AS NUMBER(12,0)),
           id_status_factura
    FROM factura
"""


INVOICE_INSERT_SQL = """
    INSERT INTO factura (
        id_proiect,
        serie,
        data_emitere,
        data_scadenta,
        total,
        id_status_factura
    )
    VALUES (
        :1, :2, :3, :4,
        :5 / 100,
        :6
    )
"""


PAYMENT_SELECT_SQL = """
    SELECT id_factura,
           data_plata,
           CAST(suma * 100 AS NUMBER(12,0)),
           id_metoda_plata,
           referinta_tranzactie,
           id_status_plata,
           observatii
    FROM plata
"""


PAYMENT_INSERT_SQL = """
    INSERT INTO plata (
        id_factura,
        data_plata,
        suma,
        id_metoda_plata,
        referinta_tranzactie,
        id_status_plata,
        observatii
    )
    VALUES (
        :1, :2,
        :3 / 100,
        :4, :5, :6, :7
    )
"""

def populate_billing(connection):

    invoices, payments, statuses = generate_billing(
        connection
    )

    with connection.cursor() as cursor:

        cursor.execute("SELECT COUNT(*) FROM factura")
        existing_invoices = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM plata")
        existing_payments = cursor.fetchone()[0]

    already_populated = existing_invoices > 0

    if already_populated:

        if (
            existing_invoices != len(invoices)
            or existing_payments != len(payments)
        ):
            raise ValueError(
                "Billing contains different data. "
                "Reset the existing dataset."
            )

        insert_or_validate(
            connection,
            "factura",
            INVOICE_SELECT_SQL,
            INVOICE_INSERT_SQL,
            invoices
        )

    else:

        if existing_payments:
            raise ValueError(
                "Unexpected existing payments."
            )

        initial_invoices = []

        for invoice in invoices:

            final_status = invoice[5]

            if final_status in (
                statuses["Platita"],
                statuses["Partial"]
            ):
                initial_status = statuses["Trimisa"]

            else:
                initial_status = final_status

            initial_invoices.append((
                *invoice[:5],
                initial_status
            ))

        insert_batch(
            connection,
            INVOICE_INSERT_SQL,
            initial_invoices,
            description="FACTURA"
        )

    # Retrieve actual Oracle-generated invoice identifiers
    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT serie, id_factura
            FROM factura
        """)

        invoice_ids = dict(cursor.fetchall())

    payment_rows = [
        (
            invoice_ids[payment[0]],
            *payment[1:]
        )
        for payment in payments
    ]

    if already_populated:

        insert_or_validate(
            connection,
            "plata",
            PAYMENT_SELECT_SQL,
            PAYMENT_INSERT_SQL,
            payment_rows
        )

    else:

        insert_batch(
            connection,
            PAYMENT_INSERT_SQL,
            payment_rows,
            description="PLATA"
        )

    # Verify that triggers produced the expected statuses
    expected_statuses = {
        invoice[1]: invoice[5]
        for invoice in invoices
    }

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT serie, id_status_factura
            FROM factura
        """)

        actual_statuses = dict(cursor.fetchall())

    if actual_statuses != expected_statuses:

        mismatches = [
            (
                series,
                expected,
                actual_statuses.get(series)
            )
            for series, expected in expected_statuses.items()
            if actual_statuses.get(series) != expected
        ]

        raise ValueError(
            f"Invoice status validation failed: "
            f"{mismatches[:10]}"
        )

    print(f"Invoices: {len(invoices)}")
    print(f"Payments: {len(payment_rows)}")
    print("Invoice statuses validated successfully.")