"""L2: cleaning of scanned pages (straighten, denoise, contrast)."""

from pathlib import Path

import cv2
import numpy as np

MAX_SKEW_DEG = 10.0   # no larger rotation is looked for: scans are never that crooked
MIN_SKEW_DEG = 0.3    # below this, the page is left as it is


def preprocess(image_path: Path, out_path: Path) -> Path:
    img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    img = _straighten(img)
    img = cv2.fastNlMeansDenoising(img, h=7)                 # gentler denoise
    img = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8)).apply(img)
    cv2.imwrite(str(out_path), img)
    return out_path


def _skew(img) -> float:
    """Rotation, in degrees, that makes the lines of text horizontal.

    When the text is straight, the rows of the image alternate between full and empty:
    the best angle is the one with the sharpest changes from one row to the next."""
    scale = 1000 / img.shape[1]
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                cv2.THRESH_BINARY_INV, 31, 25)
    h, w = ink.shape

    def sharpness(angle):
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rows = cv2.warpAffine(ink, m, (w, h)).sum(axis=1, dtype=np.float64)
        return float(np.square(np.diff(rows)).sum())

    if not ink.any():
        return 0.0
    coarse = max(np.arange(-MAX_SKEW_DEG, MAX_SKEW_DEG + 0.5, 0.5), key=sharpness)
    return float(max(np.arange(coarse - 0.5, coarse + 0.55, 0.1), key=sharpness))


def _straighten(img):
    angle = _skew(img)
    if abs(angle) < MIN_SKEW_DEG:
        return img

    h, w = img.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])   # larger canvas, so that nothing is cropped
    new_w, new_h = int(h * sin + w * cos), int(h * cos + w * sin)
    m[0, 2] += (new_w - w) / 2
    m[1, 2] += (new_h - h) / 2
    return cv2.warpAffine(img, m, (new_w, new_h), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=255)
