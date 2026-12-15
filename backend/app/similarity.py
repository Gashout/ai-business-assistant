"""
Similarity: how close are two meanings? Answer: a score between -1 and 1.

LEARN (basic English):
    Think of each vector as an ARROW pointing in some direction.
    - Two arrows pointing the SAME way    -> score close to 1  (same meaning)
    - Two arrows at a right angle (90°)   -> score close to 0  (unrelated)
    - Two arrows pointing OPPOSITE ways   -> score close to -1 (opposite)
    This score is called "cosine similarity".

Later, the database (pgvector) will do this math for us, super fast,
over thousands of chunks. Writing it once ourselves helps us understand it.
"""

import math


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError("Both vectors must have the same length.")

    dot = sum(x * y for x, y in zip(a, b))          # how much they point the same way
    length_a = math.sqrt(sum(x * x for x in a))     # length of arrow a
    length_b = math.sqrt(sum(y * y for y in b))     # length of arrow b

    if length_a == 0 or length_b == 0:
        return 0.0
    return dot / (length_a * length_b)


def top_matches(query_vector: list[float], chunk_vectors: list[list[float]], k: int = 3) -> list[tuple[int, float]]:
    """
    Return the k most similar chunks as (chunk_index, score), best first.
    Example: [(4, 0.91), (0, 0.72), (2, 0.55)] -> chunk 4 is the best match.
    """
    scores = [(index, cosine_similarity(query_vector, vector)) for index, vector in enumerate(chunk_vectors)]
    scores.sort(key=lambda pair: pair[1], reverse=True)
    return scores[:k]
