"""
Embeddings: turn text into a list of numbers that captures its MEANING.

LEARN (basic English):
    A computer can't compare meanings, but it CAN compare numbers.
    An embedding model reads a text and gives back a list of numbers (a "vector").
    Texts with SIMILAR MEANING get SIMILAR numbers, even with different words:
        "When are you open?"        -> [0.12, -0.40, 0.88, ...]
        "Opening hours: 7am to 6pm" -> [0.11, -0.38, 0.90, ...]   <- close!
        "Delivery costs 15,000 IDR" -> [-0.70, 0.25, 0.05, ...]   <- far away
    That's how RAG finds the right chunk for a question.

We use Google's gemini-embedding-2 model.
"""

from google import genai
from google.genai import types

from app.config import settings

EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_SIZE = 768  # how many numbers per text. Smaller = cheaper to store and search.


def format_document(text: str) -> str:
    """
    Add the label Gemini expects in front of a DOCUMENT chunk (something we store).

    Expected result for format_document("We open at 7am"):
        "title: none | text: We open at 7am"

    TODO (Ahmed - Day 2 part 3 challenge): return the string above using an f-string.
    """
    raise NotImplementedError("Ahmed: write format_document here!")


def format_query(question: str) -> str:
    """
    Add the label Gemini expects in front of a QUESTION (something a customer asks).

    Expected result for format_query("When are you open?"):
        "task: question answering | query: When are you open?"

    TODO (Ahmed - Day 2 part 3 challenge): return the string above using an f-string.
    """
    raise NotImplementedError("Ahmed: write format_query here!")


def get_client() -> genai.Client:
    """Create a Gemini client using the API key from .env (never hard-coded!)."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to backend/.env")
    return genai.Client(api_key=settings.gemini_api_key)


def embed_texts(texts: list[str], client=None) -> list[list[float]]:
    """
    Send texts to Gemini and get back one vector (list of numbers) per text.

    LEARN: `client=None` lets tests pass in a FAKE client, so tests don't call the
    real Gemini API (no internet, no cost, no API key needed). This trick is called
    "dependency injection".
    """
    if not texts:
        return []
    client = client or get_client()

    # Each text gets its own Content object. If we passed plain strings,
    # gemini-embedding-2 would merge them into ONE vector - not what we want.
    contents = [types.Content(parts=[types.Part.from_text(text=text)]) for text in texts]

    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=contents,
        config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_SIZE),
    )
    return [embedding.values for embedding in result.embeddings]


def embed_documents(chunks: list[str], client=None) -> list[list[float]]:
    """Embed document chunks (with the document label)."""
    return embed_texts([format_document(chunk) for chunk in chunks], client=client)


def embed_query(question: str, client=None) -> list[float]:
    """Embed one customer question (with the query label)."""
    return embed_texts([format_query(question)], client=client)[0]
