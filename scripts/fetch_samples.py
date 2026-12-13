"""Fetch the pinned, small open-source projects used by the evaluation corpus."""
from __future__ import annotations

import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "data" / "sample" / "reels"
MAX_TOTAL_BYTES = 10 * 1024 * 1024
SAMPLES = {
    "fastapi": ("0xTheProDev/fastapi-clean-example", "181bb46cf7f7e7cdb58844ba65020b1a4aadbdc3"),
    "express": ("render-examples/express-hello-world", "039c34770852fb07cef7f9f0f8534c5de408b207"),
    "react-ts": ("CodingGarden/react-ts-starter", "e268b83beeb99a6a761ef5ceb269dc2c1964753b"),
}
SKIP_PARTS = {".git", "node_modules", "dist", "build", "coverage", ".next", "vendor"}
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".mp4", ".pdf", ".zip"}
SKIP_NAMES = {"yarn.lock", "package-lock.json", "pnpm-lock.yaml", "pipfile.lock"}


def main() -> None:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, (repository, sha) in SAMPLES.items():
        request = urllib.request.Request(
            f"https://api.github.com/repos/{repository}/zipball/{sha}",
            headers={"User-Agent": "Agent-Docs-sample-fetcher"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            archive_bytes = response.read()
        extracted = DESTINATION / name
        if extracted.exists():
            shutil.rmtree(extracted)
        extracted.mkdir(parents=True)
        copied = 0
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
            if not files:
                raise RuntimeError(f"Archive vide : {repository}@{sha}")
            prefix = files[0].filename.split("/", 1)[0] + "/"
            for item in files:
                relative = item.filename.removeprefix(prefix)
                path = Path(relative)
                if not relative or any(part in SKIP_PARTS for part in path.parts):
                    continue
                if path.name.lower() in SKIP_NAMES or path.name.lower() == ".env" or path.name.lower().startswith(".env."):
                    continue
                if path.suffix.lower() in SKIP_SUFFIXES or item.file_size > MAX_TOTAL_BYTES:
                    continue
                if item.external_attr >> 16 & 0o170000 == 0o120000:
                    continue
                target = (extracted / path).resolve()
                if extracted.resolve() not in target.parents:
                    raise RuntimeError(f"Chemin d'archive invalide : {relative}")
                target.parent.mkdir(parents=True, exist_ok=True)
                content = archive.read(item)
                target.write_bytes(content)
                copied += len(content)
        total += copied
        print(f"{name}: {repository}@{sha} — {copied} octets copiés")
    if total >= MAX_TOTAL_BYTES:
        raise RuntimeError(f"Corpus trop volumineux : {total} octets")
    print(f"Total : {total} octets (< {MAX_TOTAL_BYTES})")


if __name__ == "__main__":
    main()
