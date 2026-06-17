"""
Pytest configuration and shared fixtures.

Provides reusable test fixtures for the ML pipeline tests:
- Sample images (generated, no external dependencies)
- FastAPI test client
- Mock model registry
"""

import base64
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)


@pytest.fixture
def sample_photo() -> np.ndarray:
    """Generate a simple test photo (640x640 white image with a dark rectangle as fake face)."""
    image = np.full((640, 640, 3), 255, dtype=np.uint8)
    # Draw a dark rectangle to simulate a face region
    image[200:450, 220:420] = [80, 80, 80]
    return image


@pytest.fixture
def sample_document() -> np.ndarray:
    """Generate a simple test document image (1024x640 white image with text-like patterns)."""
    image = np.full((640, 1024, 3), 255, dtype=np.uint8)
    # Draw some horizontal lines to simulate text
    for y in range(100, 500, 30):
        image[y:y+2, 100:900] = [0, 0, 0]
    return image


@pytest.fixture
def sample_photo_base64(sample_photo) -> str:
    """Convert sample photo to base64 string."""
    return _image_to_base64(sample_photo)


@pytest.fixture
def sample_document_base64(sample_document) -> str:
    """Convert sample document to base64 string."""
    return _image_to_base64(sample_document)


def _image_to_base64(image: np.ndarray) -> str:
    """Helper: convert numpy array to base64 string."""
    pil_image = Image.fromarray(image[:, :, ::-1])  # BGR → RGB
    buffer = BytesIO()
    pil_image.save(buffer, format="JPEG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")
