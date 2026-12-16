"""
Ask a question about the documents saved in the database. 🗄️🤖

Step B version: we DON'T re-read the PDF anymore. The chunks and their numbers
are already in Postgres (saved when you uploaded the PDF with POST /documents).
For each question we only embed the QUESTION, then search the database.

Needs: Docker database running + GEMINI_API_KEY in backend/.env
Run from the backend folder:

    python -m scripts.try_ask "When are you open on Saturday?"
"""

import sys

from app.answer import answer_question
from app.database import count_chunks, search_chunks
from app.embeddings import embed_query

MIN_SCORE = 0.5  # chunks less similar than this are ignored (probably unrelated)


def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "When are you open on Saturday?"

    if count_chunks() == 0:
        print("📭 The database is empty. Upload a PDF first (POST /documents at http://localhost:8000/docs)")
        return

    # 1. Retrieve: embed only the question, let the database find the closest chunks
    results = search_chunks(embed_query(question), k=3)
    context = [content for content, score in results if score >= MIN_SCORE]

    print(f"❓ {question}")
    for content, score in results:
        print(f"   📄 score {score:.2f}: {content[:70].replace(chr(10), ' ')}...")

    # 2. Generate
    print(f"🤖 {answer_question(question, context)}")


if __name__ == "__main__":
    main()
