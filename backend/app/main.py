"""
Entry point of the FastAPI backend.

LEARN: FastAPI turns normal Python functions into HTTP endpoints.
The decorator @app.get("/health") means: when someone sends a GET request
to /health, run this function and return its result as JSON.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

app = FastAPI(
    title="AI Business Assistant API",
    description="RAG assistant that answers questions from a business's own documents.",
    version="0.1.0",
)

# LEARN: CORS = which websites are allowed to call this API from a browser.
# We only allow our own frontend. Allowing "*" (everyone) is a common
# security mistake - remember this one, interviewers like to ask about it.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Health check: lets us (and later, the hosting platform) know the API is alive."""
    return {"status": "ok", "environment": settings.environment}


# TODO (Ahmed - Day 1 challenge):
# Add a GET /version endpoint that returns {"version": app.version}.
# Then write a test for it in tests/test_health.py. Run: pytest
