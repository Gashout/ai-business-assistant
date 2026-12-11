"""
LEARN: A test is code that checks your code. TestClient calls the API
without starting a real server, so tests run in milliseconds.
Run all tests from the backend folder with:  pytest
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

    
def test_version_returns_version():
    response = client.get("/version")
    assert response.status_code == 200
    assert response.json()["version"] == "0.1.0"