import random
from time import perf_counter

from faker import Faker

import config

from db import conectare_db
from lookup import inserare_lookup
from locatii import inserare_locatii
from catalog import inserare_catalog
from clienti import inserare_clienti
from proiecte import inserare_proiecte
from facturi import inserare_date_facturare


def main():

    t_start = perf_counter()

    random.seed(config.RNG_SEED)
    Faker.seed(config.RNG_SEED)
    Faker(config.FAKER_LOCALE)

    print("=" * 60)
    print("GENERATOR DATE OLTP")
    print("=" * 60)

    print(f"Profil generare: {config.ACTIVE_PROFILE}")
    print(f"Seed RNG: {config.RNG_SEED}")
    print(f"Oracle DB: {config.CONN_STR}")
    print()

    with conectare_db() as conn:

        print(f"Oracle {conn.version}")
        print()

        try:
            print("[1] tabele lookup")

            inserare_lookup(conn)

            conn.commit()

            print("Tabele lookup inserate.")
            print()

            print("[2] tabele locatie")

            inserare_locatii(conn)

            conn.commit()

            print("Tabele locatie inserate.")
            print()

            print("[3] catalog servicii")

            inserare_catalog(conn)

            conn.commit()

            print("Catalog servicii inserat.")
            print()

            print("[4] Tabel clienti")

            inserare_clienti(conn)

            conn.commit()

            print("Clienti inserati.")
            print()

            print("[5] Tabele proiecte")

            inserare_proiecte(conn)

            conn.commit()

            print("Proiecte inserate.")
            print()

            print("[6] Tabele facturare si plati")

            inserare_date_facturare(conn)

            conn.commit()

            print("Facturi si plati inserate.")
            print()

        except Exception:
            conn.rollback()
            raise

    timp = perf_counter() - t_start

    print("=" * 60)
    print(f"Finalizat in  {timp:.2f} sec.")
    print("=" * 60)


if __name__ == "__main__":
    main()