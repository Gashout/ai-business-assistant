"""
Rate limiting: stop one person from doing something too many times.

LEARN (basic English):
    Sign-up and the demo form are PUBLIC (no key needed). Without a limit,
    one person (or a bot) could create 1,000 trial shops and use 3,000 free
    Gemini answers. A rate limit says: "max N times per hour from one address".

    We remember the times of recent requests for each IP address, in memory.
    Simple, and good enough for one server. (With many servers, you'd keep
    these counts in a shared place like Redis instead.)
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window_seconds = window_seconds
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        """Count one try. Raise 429 "Too Many Requests" if `key` already used all its tries in this window."""
        self.refuse_if_full(key)
        self.hits[key].append(time.monotonic())

    def refuse_if_full(self, key: str) -> None:
        """Raise 429 if `key` has no tries left, but don't count this as a try."""
        now = time.monotonic()
        recent = self.hits[key]
        while recent and recent[0] <= now - self.window_seconds:
            recent.popleft()  # forget hits older than the window
        if len(recent) >= self.limit:
            raise HTTPException(status_code=429, detail="Too many tries. Please wait a while and try again.")

    def reset(self) -> None:
        """Forget everything (used by tests)."""
        self.hits.clear()


def client_ip(request: Request) -> str:
    # NOTE: when we deploy behind a proxy, the real visitor IP arrives in a header
    # set by the proxy. We'll handle that when we put Pearl online.
    return request.client.host if request.client else "unknown"


signup_limiter = RateLimiter(limit=3, window_seconds=60 * 60)  # 3 new shops per hour per IP
demo_limiter = RateLimiter(limit=5, window_seconds=60 * 60)    # 5 demo requests per hour per IP
order_limiter = RateLimiter(limit=10, window_seconds=60 * 60)  # 10 orders per hour per IP and shop
wrong_code_limiter = RateLimiter(limit=20, window_seconds=60 * 60)  # 20 WRONG tracking codes per hour per IP
menu_read_limiter = RateLimiter(limit=5, window_seconds=60 * 60)  # 5 AI menu reads per hour per shop
