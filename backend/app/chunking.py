"""
Chunking: cut a long text into small, overlapping pieces.

LEARN: Why overlap?
Imagine this sentence gets cut in the middle:
    chunk 1: "...our shop opens at 9am and clo"
    chunk 2: "ses at 6pm on weekdays..."
Neither chunk alone answers "when do you close?". If each chunk repeats the
last few characters of the previous one (the overlap), an idea that sits on
the border still appears complete in at least one chunk.

Example with chunk_size=10, overlap=3, text="abcdefghijklmnopqrst" (20 chars):
    chunk 1: text[0:10]  -> "abcdefghij"
    chunk 2: text[7:17]  -> "hijklmnopq"   (starts 3 chars back: "hij" repeated)
    chunk 3: text[14:24] -> "opqrst"       (last chunk can be shorter)
Each new chunk starts (chunk_size - overlap) = 7 characters after the previous one.
"""


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """
    Split `text` into chunks of at most `chunk_size` characters,
    where each chunk starts with the last `overlap` characters of the previous one.

    Rules (the tests in tests/test_chunking.py check every one):
    1. Empty text (or only spaces) -> return an empty list []
    2. Text shorter than or equal to chunk_size -> return [text] (one chunk)
    3. No chunk is longer than chunk_size
    4. Each chunk starts with the last `overlap` characters of the previous chunk
    5. Stop as soon as a chunk reaches the end of the text (no tiny duplicate chunk at the end)
    6. If overlap >= chunk_size -> raise ValueError (otherwise we'd loop forever. Why? 🤔)

    TODO (Ahmed - Day 2 challenge): replace the line below with your code.
    Hints:
      - Python slicing: text[start:end] gives the characters from start up to (not including) end
      - A `while` loop with a `start` variable that moves forward by (chunk_size - overlap)
      - Rule 5: if start + chunk_size >= len(text), this chunk is the last one -> break
    """


    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")
    if not text.strip():
        return []
    chunks = []
    start = 0
    while True:
        chunk = text[start:start + chunk_size]
        chunks.append(chunk)
        if start + chunk_size >= len(text):
            break
        start = start + (chunk_size - overlap)
    return chunks
