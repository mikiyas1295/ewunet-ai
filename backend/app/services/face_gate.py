"""Cheap face presence check (OpenCV Haar cascade shipped with OpenCV; no extra model weights).
Limitation: it can miss side-on, small or occluded faces, so a 'no face' result is reported to the
user as 'inconclusive', not as 'authentic'."""
import cv2
import numpy as np

from app.inference.base import InferenceError

_cascade = None


def has_face(rgb: np.ndarray) -> bool:
    global _cascade
    if _cascade is None:
        c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if c.empty():  # fail closed instead of silently skipping the gate
            raise InferenceError("face_gate_unavailable", "Face detection is not available on this server.")
        _cascade = c
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    s = 800 / max(h, w)
    if s < 1:
        gray = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    faces = _cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    return len(faces) > 0
