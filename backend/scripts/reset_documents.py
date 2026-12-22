"""
Delete ALL businesses, documents and chunks from your local dev database.

Run from the backend folder:

    python -m scripts.reset_documents
"""

from app.database import clear_all, count_chunks, init_db


def main() -> None:
    init_db()
    before = count_chunks()
    answer = input(f"This deletes ALL businesses and all {before} saved chunks. Type 'yes' to continue: ")
    if answer.strip().lower() != "yes":
        print("Cancelled. Nothing was deleted.")
        return
    clear_all()
    print("Done. Create a business again with: python -m scripts.create_business <slug> \"<Name>\"")


if __name__ == "__main__":
    main()
