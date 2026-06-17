"""
Image Utility Functions.

Common image operations used across the pipeline:
- Base64 decoding (receiving images from the API)
- Base64 encoding (sending images back if needed)
- Format conversion (PIL ↔ OpenCV)
"""

import base64
from io import BytesIO

import cv2
import numpy as np
from PIL import Image
from loguru import logger


def decode_base64_image(base64_string: str) -> np.ndarray:
    """
    Decode a base64-encoded image string to an OpenCV numpy array.

    The Spring Boot backend sends images as base64 strings.
    This function handles both raw base64 and data URI formats
    (e.g., "data:image/jpeg;base64,/9j/4AAQ...").

    Args:
        base64_string: Base64-encoded image string.

    Returns:
        Image as numpy array in BGR format (OpenCV default).

    Raises:
        ValueError: If the string cannot be decoded into a valid image.
    """
    try:
        # Strip data URI prefix if present
        if "," in base64_string:
            base64_string = base64_string.split(",", 1)[1]

        # Decode base64 to bytes
        image_bytes = base64.b64decode(base64_string)

        # Convert bytes to numpy array
        nparr = np.frombuffer(image_bytes, np.uint8)

        # Decode to OpenCV image (BGR)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if image is None:
            raise ValueError("Failed to decode image from base64 string")

        logger.debug(f"Decoded image: {image.shape[1]}x{image.shape[0]} pixels")
        return image

    except Exception as e:
        logger.error(f"Base64 image decoding failed: {e}")
        raise ValueError(f"Invalid base64 image: {e}")


def encode_image_base64(image: np.ndarray, format: str = ".jpg") -> str:
    """
    Encode an OpenCV image to a base64 string.

    Args:
        image: Image as numpy array (BGR).
        format: Output format ('.jpg', '.png').

    Returns:
        Base64-encoded string of the image.
    """
    _, buffer = cv2.imencode(format, image)
    return base64.b64encode(buffer).decode("utf-8")


def cv2_to_pil(image: np.ndarray) -> Image.Image:
    """Convert OpenCV BGR image to PIL RGB image."""
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def pil_to_cv2(image: Image.Image) -> np.ndarray:
    """Convert PIL RGB image to OpenCV BGR image."""
    rgb = np.array(image)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def validate_image_size(
    image: np.ndarray,
    min_width: int = 100,
    min_height: int = 100,
    max_width: int = 5000,
    max_height: int = 5000,
) -> bool:
    """
    Check if image dimensions are within acceptable bounds.

    Rejects images that are too small (likely corrupted) or too large
    (would cause memory issues during processing).
    """
    h, w = image.shape[:2]
    if w < min_width or h < min_height:
        logger.warning(f"Image too small: {w}x{h} (min: {min_width}x{min_height})")
        return False
    if w > max_width or h > max_height:
        logger.warning(f"Image too large: {w}x{h} (max: {max_width}x{max_height})")
        return False
    return True
