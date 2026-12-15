"""
Ask the bakery a question and get a REAL answer from Gemini. 🥐🤖

This is the full RAG flow: retrieve the best chunks, then generate the answer.
Needs GEMINI_API_KEY in backend/.env. Run from the backend folder:

    python -m scripts.try_ask "When are you open on Saturday?"
"""

import sys
from pathlib import Path

from app.answer import answer_question
from app.chunking import chunk_text
from app.embeddings import embed_documents, embed_query
from app.pdf_reader import extract_text_from_pdf
from app.similarity import top_matches

PDF = Path(__file__).parent.parent / "tests" / "fixtures" / "sunrise_bakery_faq.pdf"
MIN_SCORE = 0.5  # chunks less similar than this are ignored (probably unrelated)


def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "When are you open on Saturday?"

    # 1. Retrieve
    chunks = chunk_text(extract_text_from_pdf(PDF.read_bytes()), chunk_size=200, overlap=40)
    best = top_matches(embed_query(question), embed_documents(chunks), k=3)
    context = [chunks[index] for index, score in best if score >= MIN_SCORE]

    # 2. Generate
    print(f"❓ {question}")
    print(f"📚 Using {len(context)} chunk(s) as context")
    print(f"🤖 {answer_question(question, context)}")


if __name__ == "__main__":
    main()
