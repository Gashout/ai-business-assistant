"""
Security: only the shop owner (who knows the ADMIN_KEY) can change what Pearl knows.

LEARN (basic English):
    Whoever controls the documents controls what the AI tells customers.
    So uploading documents must be LOCKED. Asking questions (/chat) stays open.

    The owner sends the key in a request HEADER called "X-Admin-Key".
    A header is like a note stuck on the outside of the envelope (the request).
"""

import secrets

from fastapi import Header, HTTPException

from app.config import settings


def require_admin(x_admin_key: str | None = Header(default=None)) -> None:
    """
    A FastAPI "dependency": it runs BEFORE the endpoint. If it raises an error,
    the endpoint never runs.
    """
    # 1. "Fail closed": if nobody set an ADMIN_KEY, uploads are OFF.
    #    (The opposite, "fail open", would let EVERYONE in by mistake.)
    if not settings.admin_key:
        raise HTTPException(status_code=503, detail="Uploads are disabled until ADMIN_KEY is set.")

    # 2. Compare the keys safely.
    # LEARN: secrets.compare_digest takes the same time whether the first letter
    # is wrong or the last letter is wrong. A normal "==" stops at the first wrong
    # letter, and a hacker could measure that tiny time difference to guess the key
    # letter by letter. That attack is called a "timing attack".
    if x_admin_key is None or not secrets.compare_digest(x_admin_key, settings.admin_key):
        raise HTTPException(status_code=401, detail="Wrong or missing admin key.")
