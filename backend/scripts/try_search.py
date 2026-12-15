"""
Try REAL semantic search on the bakery PDF with Gemini. 🥐🔍

This calls the real Gemini API, so it needs GEMINI_API_KEY in backend/.env.
Run it from the backend folder:

    python -m scripts.try_search "When are you open on the weekend?"
"""

import sys
from pathlib import Path

from app.chunking import chunk_text
from app.embeddings import embed_documents, embed_query
from app.pdf_reader import extract_text_from_pdf
from app.similarity import top_matches

PDF = Path(__file__).parent.parent / "tests" / "fixtures" / "sunrise_bakery_faq.pdf"


def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "When are you open on the weekend?"

    text = extract_text_from_pdf(PDF.read_bytes())
    chunks = chunk_text(text, chunk_size=200, overlap=40)
    print(f"📄 The PDF was cut into {len(chunks)} chunks.")

    chunk_vectors = embed_documents(chunks)
    question_vector = embed_query(question)
    print(f"🧠 Each text became {len(question_vector)} numbers.\n")

    print(f"❓ Question: {question}\n")
    for rank, (index, score) in enumerate(top_matches(question_vector, chunk_vectors, k=3), start=1):
        preview = chunks[index].replace("\n", " ")[:120]
        print(f"#{rank}  score {score:.2f}  ->  {preview}...")


if __name__ == "__main__":
    main()
