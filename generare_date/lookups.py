from database import insert_batch

LOOKUPS = {
    "grad_loialitate": (
        "id_grad",
        "titlu_grad",
        [
            "Standard",
            "Bronze",
            "Silver",
            "Gold",
            "Platinum"
        ]
    ),

    "status_proiect": (
        "id_status_proiect",
        "denumire_status_proiect",
        [
            "Nou",
            "Programat",
            "In desfasurare",
            "In editare",
            "Finalizat",
            "Anulat"
        ]
    ),

    "status_factura": (
        "id_status_factura",
        "denumire_status_factura",
        [
            "Emisa",
            "Trimisa",
            "Platita",
            "Partial",
            "Anulata"
        ]
    ),

    "status_plata": (
        "id_status_plata",
        "denumire_status_plata",
        [
            "Initiata",
            "In asteptare",
            "Confirmata",
            "Esuata",
            "Rambursata"
        ]
    ),

    "metoda_plata": (
        "id_metoda_plata",
        "denumire_metoda_plata",
        [
            "Card",
            "Transfer bancar",
            "Cash",
            "Revolut",
            "PayPal"
        ]
    ),

    "unitate_serviciu": (
        "id_unitate",
        "denumire_unitate",
        [
            "proiect",
            "fisier"
        ]
    )
}


def populate_lookups(connection):

    for table, definition in LOOKUPS.items():

        id_column, name_column, values = definition

        sql = f"""
            MERGE INTO {table} t
            USING (
                SELECT :1 AS lookup_id,
                       :2 AS lookup_name
                FROM dual
            ) s
            ON (t.{id_column} = s.lookup_id)
            WHEN NOT MATCHED THEN
                INSERT ({id_column}, {name_column})
                VALUES (s.lookup_id, s.lookup_name)
        """

        rows = list(enumerate(values, start=1))

        insert_batch(
            connection,
            sql,
            rows,
            description=table.upper()
        )

        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {id_column}, {name_column} "
                f"FROM {table}"
            )

            actual = dict(cursor.fetchall())

            if actual != dict(rows):
                raise ValueError(
                    f"Unexpected lookup values in {table}"
                )