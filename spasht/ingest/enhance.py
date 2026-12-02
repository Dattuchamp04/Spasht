"""Shadow-proof photo clean-up for RapidOCR. Contributed by Sridatta Khoday (team Spasht).

Phone photos of lab reports often have a hand or phone shadow across them. This divides the page by its
own blurred background (shadows go flat, ink stays dark) and straightens the page. RapidOCR reads the result.

Measured on the 20 evalset photos (RapidOCR, values read correctly / wrong):
    no clean-up            phone 197 / 0    awful 53 / 8
    clean-up with CLAHE    phone 180 / 4    awful 41 / 14   <- CLAHE sharpened noise and erased decimal points
    clean-up, no CLAHE     phone 195 / 1    awful 71 / 8    <- what Spasht uses
So the contrast boost (CLAHE) is off by default; SPASHT_CLAHE=1 turns it back on.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageOps


def available() -> bool:
    try:
        import cv2  # noqa: F401   (installed with rapidocr-onnxruntime)
        return True
    except Exception:
        return False


def upscale_if_needed(img, min_width: int = 1600):
    import cv2
    h, w = img.shape[:2]
    if w < min_width:
        s = min_width / float(w)
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    return img


def lighting_map(gray):
    """The page's lighting with the text removed: a 15x15 elliptical closing wipes out dark strokes,
    then a 51x51 blur smooths what is left into an illumination map."""
    import cv2
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    closed = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    return cv2.GaussianBlur(closed, (51, 51), 0)


def remove_shadows(gray):
    """out = gray / lighting * 255: paper goes white everywhere, ink stays dark even inside a shadow."""
    import cv2
    return cv2.divide(gray, lighting_map(gray), scale=255)


def deskew(gray):
    import cv2
    inv = cv2.bitwise_not(gray)
    thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) < 50:
        return gray
    angle = cv2.minAreaRect(coords)[-1]
    angle = -(90 + angle) if angle < -45 else -angle
    if abs(angle) < 0.5 or abs(angle) > 15:      # ignore jitter and 90-degree misdetections
        return gray
    h, w = gray.shape[:2]
    m = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    return cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def enhance(img: Image.Image) -> Image.Image:
    """PIL image in, cleaned grayscale PIL image out."""
    import cv2
    rgb = np.asarray(ImageOps.exif_transpose(img).convert("RGB"))
    gray = cv2.cvtColor(upscale_if_needed(rgb), cv2.COLOR_RGB2GRAY)
    flat = remove_shadows(gray)
    if os.environ.get("SPASHT_CLAHE") == "1":
        flat = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(flat)
    return Image.fromarray(deskew(flat))
