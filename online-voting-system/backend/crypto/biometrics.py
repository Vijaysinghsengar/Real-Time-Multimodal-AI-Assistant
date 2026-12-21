"""OpenCV Facial Recognition & Basic Liveness Verification for Phase 2 MFA."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np


_CASCADE_PATH = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
_FACE_CASCADE = cv2.CascadeClassifier(_CASCADE_PATH)


def decode_base64_image(data_url_or_b64: str) -> Optional[np.ndarray]:
    """Decode a base64-encoded PNG/JPEG (or data URL) into an OpenCV BGR image."""
    if not data_url_or_b64:
        return None
    raw = data_url_or_b64.strip()
    if "," in raw and raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    try:
        img_bytes = base64.b64decode(raw, validate=True)
    except Exception:
        return None
    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return img


def check_liveness(img: np.ndarray, prev_img: Optional[np.ndarray] = None) -> Tuple[bool, str, dict]:
    """Evaluate image quality, sharpness, brightness, and optional multi-frame motion."""
    if img is None or img.size == 0:
        return False, "Empty or unreadable image", {}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    metrics = {
        "brightness": round(brightness, 2),
        "contrast": round(contrast, 2),
        "sharpness": round(lap_var, 2),
    }

    if brightness < 20 or brightness > 245:
        return False, "Poor lighting detected for liveness check", metrics
    if contrast < 8.0:
        return False, "Image contrast too low (possible static/blank frame)", metrics
    if lap_var < 5.0:
        return False, "Image too blurry for biometric verification", metrics

    if prev_img is not None and prev_img.shape == img.shape:
        prev_gray = cv2.cvtColor(prev_img, cv2.COLOR_BGR2GRAY)
        diff = float(np.mean(cv2.absdiff(gray, prev_gray)))
        metrics["motion_delta"] = round(diff, 3)
        if diff < 0.2:
            return False, "No micro-motion detected between liveness frames", metrics

    return True, "Liveness checks passed", metrics


def extract_face_descriptor(img: np.ndarray) -> Tuple[Optional[List[float]], dict]:
    """Detect primary face (or central ROI fallback) and extract normalized feature vector."""
    if img is None or img.size == 0:
        return None, {"face_detected": False}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray_eq = cv2.equalizeHist(gray)

    faces = []
    if not _FACE_CASCADE.empty():
        faces = _FACE_CASCADE.detectMultiScale(
            gray_eq, scaleFactor=1.1, minNeighbors=4, minSize=(40, 40)
        )

    face_detected = len(faces) > 0
    if face_detected:
        x, y, w, h = max(faces, key=lambda rect: rect[2] * rect[3])
        roi = gray_eq[y : y + h, x : x + w]
    else:
        # Fallback to centered crop for controlled enrollment/test avatars
        h_img, w_img = gray_eq.shape
        margin_y, margin_x = h_img // 6, w_img // 6
        roi = gray_eq[margin_y : h_img - margin_y, margin_x : w_img - margin_x]
        if roi.size == 0:
            roi = gray_eq

    resized = cv2.resize(roi, (32, 32), interpolation=cv2.INTER_AREA)
    # Combine normalized intensity grid + 4x4 block gradient histograms
    gx = cv2.Sobel(resized, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(resized, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)

    intensity_feat = cv2.resize(resized, (16, 16), interpolation=cv2.INTER_AREA).flatten().astype(np.float32)
    edge_feat = cv2.resize(mag, (16, 16), interpolation=cv2.INTER_AREA).flatten().astype(np.float32)

    combined = np.concatenate([intensity_feat / 255.0, edge_feat / (np.max(edge_feat) + 1e-6)])
    norm = float(np.linalg.norm(combined))
    if norm > 0:
        combined = combined / norm

    return [round(float(v), 6) for v in combined.tolist()], {"face_detected": bool(face_detected)}


def compare_face_descriptors(
    enrolled_json: str,
    probe_vec: List[float],
    threshold: float = 0.84,
) -> Tuple[bool, float]:
    """Compare stored biometric descriptor against probe descriptor via cosine similarity."""
    try:
        enrolled = np.array(json.loads(enrolled_json), dtype=np.float32)
        probe = np.array(probe_vec, dtype=np.float32)
        if enrolled.shape != probe.shape or enrolled.size == 0:
            return False, 0.0
        denom = float(np.linalg.norm(enrolled) * np.linalg.norm(probe))
        if denom == 0.0:
            return False, 0.0
        sim = float(np.dot(enrolled, probe) / denom)
        return sim >= threshold, round(sim, 4)
    except Exception:
        return False, 0.0
