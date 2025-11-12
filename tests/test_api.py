"""Tests for API endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check():
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "database" in data
    assert "redis" in data
    assert "worker" in data


def test_generate_tutorial_missing_fields():
    """Test generate endpoint with missing fields."""
    response = client.post("/api/v1/generate", json={})
    assert response.status_code == 422  # Validation error


def test_get_job_not_found():
    """Test getting non-existent job."""
    response = client.get("/api/v1/jobs/non-existent-id")
    assert response.status_code == 404


def test_get_job_result_not_found():
    """Test getting result for non-existent job."""
    response = client.get("/api/v1/jobs/non-existent-id/result")
    assert response.status_code == 404

