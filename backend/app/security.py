"""
Security: who is allowed to do what.

LEARN (basic English), the apartment building:
    - ADMIN_KEY (in .env)  = YOUR master key, as the building manager.
                             It can create new businesses and manage any of them.
    - Business key         = each shop owner's own key. It opens ONLY their shop.
    - Customers            = need no key: they can only ask questions (/chat).

The key is sent in a request HEADER called "X-Admin-Key".
"""

import hashlib
import secrets

from fastapi import Header, HTTPException

from app.config import settings
from app.database import get_business


def new_business_key() -> str:
    """A long random key for a shop owner (like the ones you made for ADMIN_KEY)."""
    return secrets.token_urlsafe(32)


def hash_key(key: str) -> str:
    """
    LEARN: we NEVER store a shop's key in the database, only its "hash":
    a fingerprint that can't be turned back into the key.
    If someone steals the database, they still don't get the keys.
    (Our keys are long and random, so SHA-256 is fine. For human PASSWORDS,
    which are short and guessable, you'd use a slow hash like bcrypt or argon2.)
    """
    return hashlib.sha256(key.encode()).hexdigest()


def is_platform_admin(key: str | None) -> bool:
    # "Fail closed": no ADMIN_KEY set = nobody is the platform admin.
    if not settings.admin_key or key is None:
        return False
    # LEARN: compare_digest takes the same time whatever is wrong, which blocks "timing attacks".
    return secrets.compare_digest(key, settings.admin_key)


def require_admin(x_admin_key: str | None = Header(default=None)) -> None:
    """Only YOU (the platform admin) can create businesses."""
    if not settings.admin_key:
        raise HTTPException(status_code=503, detail="Admin actions are disabled until ADMIN_KEY is set.")
    if not is_platform_admin(x_admin_key):
        raise HTTPException(status_code=401, detail="Wrong or missing admin key.")


def require_business_admin(slug: str, x_admin_key: str | None = Header(default=None)) -> dict:
    """
    The shop owner (with THEIR key) or the platform admin can manage this business.
    Returns the business, so the endpoint knows WHICH shop it is working on.
    """
    business = get_business(slug)
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found.")
    if is_platform_admin(x_admin_key):
        return business
    if x_admin_key is None or not secrets.compare_digest(hash_key(x_admin_key), business["admin_key_hash"]):
        raise HTTPException(status_code=401, detail="Wrong or missing admin key.")
    return business
