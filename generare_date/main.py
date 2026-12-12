import random
from time import perf_counter

from faker import Faker

import config

from database import connect
from lookups import populate_lookups
from geography import populate_geography
from catalog import populate_catalog
from clients import populate_clients
from projects import populate_projects
from billing import populate_billing


def main():

    start_time = perf_counter()

    random.seed(config.RANDOM_SEED)
    Faker.seed(config.RANDOM_SEED)
    Faker(config.FAKER_LOCALE)

    print("=" * 60)
    print("OLTP DATA GENERATOR")
    print("=" * 60)

    print(f"Profile: {config.ACTIVE_PROFILE}")
    print(f"Random seed: {config.RANDOM_SEED}")
    print(f"Oracle DSN: {config.DB_DSN}")
    print()

    with connect() as connection:

        print(f"Connected to Oracle {connection.version}")
        print()

        try:
            print("[1] Populating lookup tables")

            populate_lookups(connection)

            connection.commit()

            print("Lookup tables populated successfully.")
            print()

            print("[2] Populating geographical data")

            populate_geography(connection)

            connection.commit()

            print("Geographical data populated successfully.")
            print()

            print("[3] Populating catalog")

            populate_catalog(connection)

            connection.commit()

            print("Catalog populated successfully.")
            print()

            print("[4] Populating clients")

            populate_clients(connection)

            connection.commit()

            print("Clients populated successfully.")
            print()

            print("[5] Populating projects")

            populate_projects(connection)

            connection.commit()

            print("Projects populated successfully.")
            print()

            print("[6] Populating billing")

            populate_billing(connection)

            connection.commit()

            print("Billing populated successfully.")
            print()

        except Exception:
            connection.rollback()
            raise

    elapsed = perf_counter() - start_time

    print("=" * 60)
    print(f"Completed in {elapsed:.2f} seconds")
    print("=" * 60)


if __name__ == "__main__":
    main()