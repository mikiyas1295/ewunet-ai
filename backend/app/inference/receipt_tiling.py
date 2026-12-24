import cv2
import numpy as np


def prep_image(im, max_side=1280):
    """shrink only if the image is bigger than max_side (never enlarge)"""
    s = max_side / max(im.shape[:2])
    return cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else im


def _positions(n, tile, stride):
    if n <= tile:
        return [0]
    pos = list(range(0, n - tile + 1, stride))
    if pos[-1] != n - tile:
        pos.append(n - tile)
    return pos


def predict_map(run_fn, im, tile=512, stride=384, batch=8):
    """Slide a tile x tile window over the WHOLE image at full resolution and average the overlaps.
    run_fn(uint8 array (n, tile, tile, 3)) -> float array (n, tile, tile) of tamper probabilities.
    Returns a probability map with the same height/width as im."""
    h, w = im.shape[:2]
    ph, pw = max(h, tile), max(w, tile)
    if (ph, pw) != (h, w):
        im = cv2.copyMakeBorder(im, 0, ph - h, 0, pw - w, cv2.BORDER_REPLICATE)
    pos = [(y, x) for y in _positions(ph, tile, stride) for x in _positions(pw, tile, stride)]
    acc = np.zeros((ph, pw), np.float32)
    cnt = np.zeros((ph, pw), np.float32)
    for i in range(0, len(pos), batch):
        chunk = pos[i:i + batch]
        out = run_fn(np.stack([im[y:y + tile, x:x + tile] for y, x in chunk]))
        for (y, x), p in zip(chunk, out):
            acc[y:y + tile, x:x + tile] += p
            cnt[y:y + tile, x:x + tile] += 1
    return (acc / np.maximum(cnt, 1))[:h, :w]


def image_score(prob, topk_frac=0.0002, min_k=100):
    """one number per image = mean of the most suspicious pixels"""
    flat = prob.ravel()
    k = int(min(len(flat), max(min_k, topk_frac * len(flat))))
    return float(np.partition(flat, len(flat) - k)[len(flat) - k:].mean())
