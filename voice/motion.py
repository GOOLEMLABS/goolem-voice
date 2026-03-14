"""Motion detection between consecutive frames using Pillow.

Compares grayscale thumbnails to determine if the scene changed
enough to justify processing with vision/face recognition.
"""

import base64
import io
import logging

from PIL import Image

logger = logging.getLogger(__name__)

# Thumbnail resolution for comparison (low CPU cost)
_THUMB_SIZE = (160, 120)


class MotionDetector:
    """Detects motion by comparing consecutive JPEG frames.

    Parameters:
        threshold: minimum per-pixel difference (0-255) to consider it "changed".
        min_percent: minimum percentage of changed pixels to declare motion.
    """

    def __init__(self, threshold: int = 30, min_percent: float = 2.0):
        self.threshold = threshold
        self.min_percent = min_percent
        self._prev_pixels: bytes | None = None

    def check(self, image_b64: str) -> tuple[bool, float]:
        """Compare the current frame with the previous one.

        Returns (has_motion, score) where score is the percentage of pixels
        that changed above the threshold. The first frame always returns
        (True, 100.0). If decoding fails, returns (True, -1.0) to let the
        frame through (fail-open).
        """
        try:
            raw = base64.b64decode(image_b64)
            img = Image.open(io.BytesIO(raw))
            img = img.convert("L").resize(_THUMB_SIZE, Image.NEAREST)
            current = img.tobytes()
        except Exception:
            logger.debug("Error decoding frame, fail-open")
            return True, -1.0

        prev = self._prev_pixels
        self._prev_pixels = current

        # First frame: no previous reference
        if prev is None:
            return True, 100.0

        # Pixel-by-pixel difference
        total = len(current)
        changed = sum(
            1 for a, b in zip(current, prev) if abs(a - b) > self.threshold
        )
        score = (changed / total) * 100.0

        return score >= self.min_percent, score

    def reset(self):
        """Clear the reference frame (next frame will always be processed)."""
        self._prev_pixels = None
