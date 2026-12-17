from db import validare_sau_inserare

LISTA_LOOKUP = {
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


def inserare_lookup(conn):

    for tabel, date in LISTA_LOOKUP.items():

        col_id, col_nume, val = date

        q_select = f"""
            SELECT {col_id}, {col_nume}
            FROM {tabel}
        """

        q_insert = f"""
            INSERT INTO {tabel} (
                {col_id},
                {col_nume}
            )
            VALUES (:1, :2)
        """

        randuri = list(enumerate(val, start=1))

        validare_sau_inserare(
            conn,
            tabel,
            q_select,
            q_insert,
            randuri
        )