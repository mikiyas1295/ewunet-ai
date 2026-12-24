"""Make a small, safe zip of the project to send to Claude.

Run from the project root (the folder that contains backend/ and frontend/):
    python make_zip.py

It leaves out virtual environments, node_modules, build output, model weights, databases,
uploaded files and your .env file (which contains secrets). The zip is written NEXT TO the
project folder, so it never includes itself."""
import os
import sys
import zipfile
from pathlib import Path

SKIP_DIRS = {".venv", "venv", "env", "node_modules", ".next", "__pycache__", ".git", ".pytest_cache", ".mypy_cache",
             "private_storage", "storage", "uploads", "dist", "build", "coverage", ".idea", ".vscode", "pgdata", "postgres_data"}
SKIP_EXT = {".pt", ".pth", ".onnx", ".h5", ".keras", ".safetensors", ".ckpt", ".bin", ".npy", ".npz", ".pkl",
            ".db", ".sqlite", ".sqlite3", ".zip", ".7z", ".rar", ".tar", ".gz", ".mp4", ".mov", ".webm", ".log", ".pyc"}
SKIP_NAMES = {".env", ".env.local", ".env.production", ".DS_Store", "Thumbs.db"}  # secrets: .env.example IS included
MAX_FILE_MB = 5  # anything bigger is almost certainly data, not source code


def main() -> int:
    root = Path.cwd()
    if not (root / "backend").is_dir():
        print("Run this from the project root (the folder containing backend/). Current folder:", root)
        return 1
    out = root.parent / f"{root.name}-share.zip"
    included, skipped_big, total = [], [], 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                p = Path(dirpath) / name
                if name in SKIP_NAMES or p.suffix.lower() in SKIP_EXT or p == out:
                    continue
                size = p.stat().st_size
                if size > MAX_FILE_MB * 1024 * 1024:
                    skipped_big.append((p.relative_to(root), size))
                    continue
                z.write(p, Path(root.name) / p.relative_to(root))
                included.append((p.relative_to(root), size))
                total += size
    print(f"Created: {out}")
    print(f"Files: {len(included)} | uncompressed: {total / 1e6:.1f} MB | zip: {out.stat().st_size / 1e6:.1f} MB")
    for rel, size in sorted(included, key=lambda x: -x[1])[:5]:
        print(f"  largest included: {rel} ({size / 1e6:.2f} MB)")
    for rel, size in skipped_big:
        print(f"  skipped (over {MAX_FILE_MB} MB): {rel} ({size / 1e6:.1f} MB)")
    if out.stat().st_size > 100e6:
        print("WARNING: still over 100 MB. Check the 'largest included' list above and tell me what it is.")
    print("Not included on purpose: .env, venvs, node_modules, model weights, databases, uploads.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
