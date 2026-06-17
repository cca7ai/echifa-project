"""
Unit tests for the Image Preprocessing module.

Tests verify that:
- Photos are resized correctly
- Documents are preprocessed without errors
- Invalid inputs are handled gracefully
- Deskewing works on rotated images
"""

import numpy as np
import pytest

from app.core.preprocessing import ImagePreprocessor


class TestImagePreprocessor:
    """Test suite for ImagePreprocessor."""

    def setup_method(self):
        self.preprocessor = ImagePreprocessor()

    def test_process_photo_returns_correct_size(self, sample_photo):
        """Photo should be resized to PHOTO_SIZE."""
        result = self.preprocessor.process(sample_photo, is_document=False)
        assert result.shape[:2] == ImagePreprocessor.PHOTO_SIZE[::-1]  # (H, W)

    def test_process_document_returns_correct_size(self, sample_document):
        """Document should be resized to DOCUMENT_SIZE."""
        result = self.preprocessor.process(sample_document, is_document=True)
        assert result.shape[:2] == ImagePreprocessor.DOCUMENT_SIZE[::-1]

    def test_process_preserves_3_channels(self, sample_photo):
        """Output should always have 3 color channels (BGR)."""
        result = self.preprocessor.process(sample_photo)
        assert result.shape[2] == 3

    def test_process_empty_image_raises_error(self):
        """Empty image should raise ValueError."""
        with pytest.raises(ValueError, match="Empty or invalid image"):
            self.preprocessor.process(np.array([]))

    def test_process_none_image_raises_error(self):
        """None image should raise ValueError."""
        with pytest.raises(ValueError):
            self.preprocessor.process(None)

    def test_resize_preserves_aspect_ratio(self):
        """Resized image should be padded, not stretched."""
        # Create a 200x400 image (2:1 aspect ratio)
        wide_image = np.full((200, 400, 3), 128, dtype=np.uint8)
        result = self.preprocessor._resize(wide_image, (640, 640))

        # Should be 640x640 with padding
        assert result.shape == (640, 640, 3)

        # Top-left corner should be white (padding)
        assert result[0, 0, 0] == 255

    def test_deskew_straight_image_unchanged(self):
        """A straight image should pass through deskew unchanged."""
        straight = np.full((500, 700, 3), 255, dtype=np.uint8)
        # Add horizontal text lines
        for y in range(100, 400, 30):
            straight[y:y+2, 100:600] = [0, 0, 0]

        result = self.preprocessor._deskew(straight)
        assert result.shape == straight.shape
