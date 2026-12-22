"""
Create a new business (shop) and print its owner's admin key ONCE.

Run from the backend folder (Docker database running):

    python -m scripts.create_business sunrise-bakery "Sunrise Bakery"

LEARN: the key is printed only now. The database stores just its hash,
so if it's lost, you create a new key (you can't "look it up" later).
"""

import sys

import psycopg

from app.database import create_business, init_db
from app.security import hash_key, new_business_key


def main() -> None:
    if len(sys.argv) != 3:
        print('Usage: python -m scripts.create_business <slug> "<Business Name>"')
        return
    slug, name = sys.argv[1], sys.argv[2]

    init_db()
    key = new_business_key()
    try:
        create_business(slug, name, hash_key(key))
    except psycopg.errors.UniqueViolation:
        print(f"A business with the slug '{slug}' already exists.")
        return

    print(f"Created: {name}  (slug: {slug})")
    print(f"Owner's admin key (shown only once, keep it safe): {key}")


if __name__ == "__main__":
    main()
