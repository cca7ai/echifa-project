"""
Integration tests for the verification pipeline endpoint.

Tests the /api/v1/verify endpoint end-to-end.
"""

import pytest


class TestVerificationEndpoint:
    """Test suite for POST /api/v1/verify."""

    def test_health_check(self, client):
        """Health endpoint should return 200."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "echifa-ml"

    def test_verify_missing_fields_returns_422(self, client):
        """Request with missing required fields should return 422."""
        response = client.post("/api/v1/verify", json={})
        assert response.status_code == 422

    def test_verify_invalid_base64_returns_error(self, client):
        """Invalid base64 image should cause an error."""
        payload = {
            "dossier_id": "TEST-001",
            "photo_base64": "not-valid-base64!!!",
            "document_base64": "also-not-valid!!!",
            "declared_document_type": "carte_identite",
            "form_data": {
                "nom": "TEST",
                "prenom": "User",
                "date_naissance": "1990-01-01",
                "numero_affiliation": "AFF-TEST",
            },
            "cnas_data": {
                "nom": "TEST",
                "prenom": "User",
                "date_naissance": "1990-01-01",
                "numero_affiliation": "AFF-TEST",
            },
        }
        response = client.post("/api/v1/verify", json=payload)
        # Should fail during image decoding
        assert response.status_code in [422, 500]
