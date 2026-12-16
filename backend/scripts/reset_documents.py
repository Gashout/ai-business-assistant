"""
Delete ALL saved documents and chunks from the database (your local dev database).

Use it when you want to upload a fresh version of a PDF.
Run from the backend folder:

    python -m scripts.reset_documents
"""

from app.database import clear_all, count_chunks


def main() -> None:
    before = count_chunks()
    answer = input(f"This deletes all {before} saved chunks. Type 'yes' to continue: ")
    if answer.strip().lower() != "yes":
        print("Cancelled. Nothing was deleted.")
        return
    clear_all()
    print(f"Done. Deleted {before} chunks. Upload your PDF again at http://localhost:8000/docs")


if __name__ == "__main__":
    main()
