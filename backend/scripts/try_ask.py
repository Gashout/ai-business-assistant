"""
Ask a question about the documents saved in the database. 🗄️🤖

Step B version: we DON'T re-read the PDF anymore. The chunks and their numbers
are already in Postgres (saved when you uploaded the PDF with POST /documents).
For each question we only embed the QUESTION, then search the database.

Needs: Docker database running + GEMINI_API_KEY in backend/.env
Run from the backend folder:

    python -m scripts.try_ask "When are you open on Saturday?" sunrise-bakery
"""

import sys

from app.answer import answer_question
from app.database import count_chunks, get_business, search_chunks
from app.embeddings import embed_query

MIN_SCORE = 0.5  # chunks less similar than this are ignored (probably unrelated)


def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "When are you open on Saturday?"
    slug = sys.argv[2] if len(sys.argv) > 2 else "sunrise-bakery"

    business = get_business(slug)
    if business is None:
        print(f"🏪 No business called '{slug}'. Create it: python -m scripts.create_business {slug} \"Name\"")
        return
    if count_chunks(business["id"]) == 0:
        print(f"📭 {business['name']} has no documents yet. Upload a PDF on the admin page.")
        return

    # 1. Retrieve: embed only the question, let the database find the closest chunks
    results = search_chunks(business["id"], embed_query(question), k=3)
    context = [content for content, score in results if score >= MIN_SCORE]

    print(f"🏪 {business['name']}")
    print(f"❓ {question}")
    for content, score in results:
        print(f"   📄 score {score:.2f}: {content[:70].replace(chr(10), ' ')}...")

    # 2. Generate
    print(f"🤖 {answer_question(question, context)}")


if __name__ == "__main__":
    main()
