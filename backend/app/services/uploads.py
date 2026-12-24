"""Upload validation: size cap while streaming, magic bytes (not extension/MIME header), pixel cap."""
import io
import re
from dataclasses import dataclass

import numpy as np
from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.api.deps import err
from app.core.config import get_settings


@dataclass
class ImageInfo:
    mime: str
    width: int
    height: int


def clean_name(name: str | None) -> str:
    """Display-only. Strips any path and control characters; never used to build a path."""
    n = (name or "upload").replace("\\", "/").split("/")[-1]
    n = re.sub(r"[\x00-\x1f\x7f<>\"']", "", n).strip()
    return n[:255] or "upload"


async def read_capped(f: UploadFile, max_bytes: int) -> bytes:
    buf = bytearray()
    while chunk := await f.read(1024 * 1024):
        buf += chunk
        if len(buf) > max_bytes:
            raise err(413, "too_large", f"File is larger than {max_bytes // (1024 * 1024)} MB.")
    if not buf:
        raise err(422, "empty_file", "The file is empty.")
    return bytes(buf)


def sniff_image(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_image(data: bytes) -> ImageInfo:
    s = get_settings()
    mime = sniff_image(data)
    if not mime:
        raise err(415, "unsupported_type", "Only JPEG, PNG or WebP images are supported.")
    Image.MAX_IMAGE_PIXELS = s.max_image_pixels  # Pillow raises on decompression bombs
    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size  # header only
            if w * h > s.max_image_pixels:
                raise err(413, "too_many_pixels", "Image resolution is too large.")
            if min(w, h) < s.min_image_side:
                raise err(422, "too_small", f"Image must be at least {s.min_image_side}px on each side.")
            im.verify()
    except Image.DecompressionBombError:
        raise err(413, "too_many_pixels", "Image resolution is too large.")
    except (UnidentifiedImageError, SyntaxError, OSError):
        raise err(422, "corrupt_image", "The image is corrupted or cannot be read.")
    return ImageInfo(mime, w, h)


def decode_rgb(data: bytes) -> np.ndarray:
    """Decode to RGB uint8 honouring EXIF rotation. Pixels only: no metadata is carried forward."""
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        return np.asarray(im)


def sniff_video(head: bytes) -> str | None:
    if head[4:8] == b"ftyp":
        return "video/quicktime" if head[8:12] == b"qt  " else "video/mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    return None


async def stream_to_storage(f: UploadFile, max_bytes: int):
    """Streams an upload to private storage without holding it in RAM. Returns (key, size, sha256, mime).
    The partial file is removed on any failure."""
    import hashlib
    from app.services.storage import get_storage
    st = get_storage()
    key, path = st.open_new()
    h, size, head = hashlib.sha256(), 0, b""
    try:
        with open(path, "xb") as out:
            while chunk := await f.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise err(413, "too_large", f"File is larger than {max_bytes // (1024 * 1024)} MB.")
                if len(head) < 16:
                    head += chunk[: 16 - len(head)]
                h.update(chunk)
                out.write(chunk)
        if size == 0:
            raise err(422, "empty_file", "The file is empty.")
        mime = sniff_video(head)
        if not mime:
            raise err(415, "unsupported_type", "Only MP4, MOV or WebM videos are supported.")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return key, size, h.hexdigest(), mime


def probe_video(path) -> dict:
    """Header-level probe with OpenCV. Rejects unreadable, too long, or too large-frame videos."""
    import cv2
    s = get_settings()
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise err(422, "corrupt_video", "The video is corrupted or cannot be read.")
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    finally:
        cap.release()
    if fps <= 0 or n <= 0 or w <= 0 or h <= 0:
        raise err(422, "corrupt_video", "The video is corrupted or cannot be read.")
    dur = n / fps
    if dur > s.max_video_seconds + 0.5:
        raise err(422, "too_long", f"Video is longer than {s.max_video_seconds} seconds.")
    if w * h > s.video_max_frame_pixels:
        raise err(413, "too_many_pixels", "Video resolution is too large.")
    return {"fps": fps, "frames": int(n), "width": w, "height": h, "duration_s": dur}
