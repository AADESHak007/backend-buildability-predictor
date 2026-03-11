import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    """Verify the API is alive."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_analyze_endpoint_structure():
    """Verify the analyze endpoint exists and returns 422 on invalid data (sanity check)."""
    response = client.post("/analyze/", json={})
    assert response.status_code == 422  # Validation error is expected for empty body
