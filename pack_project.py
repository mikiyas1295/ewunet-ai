"""Pack Ewunet AI source code and a status report into a small zip.

Put this file in the project root (next to docker-compose) and run:
    python pack_project.py
Model weights, images, datasets and .env values are NOT included.
"""
import os
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "ewunet_code.zip"
MAX_BYTES = 1_000_000

SKIP_DIRS = {"node_modules", ".next", ".git", "__pycache__", ".venv", "venv",
             ".pytest_cache", ".mypy_cache", "coverage", "dist"}
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json",
            ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".md", ".txt",
            ".sql", ".css", ".html", ".sh", ".ps1", ".bat", ".mako"}
SPECIAL = {".env.example", ".gitignore", ".dockerignore", "Caddyfile"}
CONFIG_EXT = {".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf"}

URL_PASS = re.compile(r"(://[^:/\s'\"]+:)[^@\s'\"]+(@)")
SECRET = re.compile(
    r"(?im)((?:password|passwd|secret|token|api_key|secret_key)[\w]*\s*[=:]\s*)"
    r"(?!\$\{)[^\s&,]+")
BEARER = re.compile(r"(?i)(bearer\s+)[\w.\-]+")


def redact(text, strict=False):
    text = URL_PASS.sub(r"\1***\2", text)
    text = BEARER.sub(r"\1***", text)
    if strict:
        text = SECRET.sub(r"\1***", text)
    return text


def wanted(path):
    name = path.name
    if name in SPECIAL or name.startswith("Dockerfile"):
        return True
    if name.startswith(".env"):
        return False
    ext = path.suffix.lower()
    if ext not in CODE_EXT:
        return False
    if ext in {".json", ".txt", ".yml", ".yaml"} and re.search(
            r"secret|credential", name, re.I):
        return False
    return True


def run(cmd):
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        return redact(r.stdout + r.stderr, strict=True)
    except Exception as e:
        return f"Could not run: {e}\n"


def report():
    lines = ["=== MODEL FILES (names and sizes only) ==="]
    models = ROOT / "model_artifacts"
    found = [p for p in models.rglob("*") if p.is_file()] if models.exists() else []
    for p in found:
        lines.append(f"{p.relative_to(ROOT).as_posix()}  {p.stat().st_size:,} bytes")
    if not found:
        lines.append("NO FILES FOUND in model_artifacts")

    lines.append("\n=== .env KEY NAMES (values hidden) ===")
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, value = line.split("=", 1)
                lines.append(f"{key.strip()} = {'(set)' if value.strip() else '(EMPTY)'}")

    for cmd in (["docker", "--version"],
                ["docker", "compose", "ps", "-a"],
                ["docker", "compose", "logs", "--no-color", "--tail", "200"]):
        lines.append(f"\n=== {' '.join(cmd)} ===\n{run(cmd)}")
    return "\n".join(lines)


def main():
    count, skipped = 0, []
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS
                       and not (Path(folder, d) / "pyvenv.cfg").exists()]
            for name in files:
                path = Path(folder, name)
                if not wanted(path):
                    continue
                rel = path.relative_to(ROOT).as_posix()
                if path.stat().st_size > MAX_BYTES:
                    skipped.append(rel)
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
                strict = path.suffix.lower() in CONFIG_EXT
                z.writestr(rel, redact(text, strict))
                count += 1
        note = "\n\n=== SKIPPED (too large) ===\n" + "\n".join(skipped)
        z.writestr("STATUS_REPORT.txt", report() + note)

    print(f"Done: {count} files -> {OUT.name} "
          f"({OUT.stat().st_size / 1_000_000:.2f} MB)")


if __name__ == "__main__":
    main()
