"""Exercise the nine archive contracts through the real upload API."""
from __future__ import annotations

import io
import json
import stat
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app
from fastapi.testclient import TestClient


def zipped(path: str, content: str = "x = 1\n") -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(path, content)
    return data.getvalue()


def encrypted_zip() -> bytes:
    data = bytearray(zipped("secret.txt"))
    local = data.index(b"PK\x03\x04")
    central = data.index(b"PK\x01\x02")
    data[local + 6] |= 1
    data[central + 8] |= 1
    return bytes(data)


def special_file_zip() -> bytes:
    data = io.BytesIO()
    link = zipfile.ZipInfo("link.py")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(link, "target.py")
    return data.getvalue()


def cases() -> list[tuple[str, bytes, int, int | None]]:
    return [
        ("edge_zip_traversal", zipped("../escape.py"), 400, None),
        ("edge_encrypted_archive", encrypted_zip(), 400, None),
        ("edge_special_file", special_file_zip(), 400, None),
        ("edge_invalid_zip", b"not a ZIP", 400, None),
        ("edge_empty_zip", zipfile_empty(), 200, 0),
        ("edge_exotic_filename", zipped("资料/module.py"), 200, 1),
        ("edge_zero_byte_file", zipped("empty.py", ""), 200, 1),
        ("edge_invalid_syntax", zipped("invalid.py", "def broken(:\n"), 200, 1),
        ("edge_relative_dotdot", zipped("pkg/module.py", "from ..outside import missing\n"), 200, 1),
    ]


def zipfile_empty() -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w"):
        pass
    return data.getvalue()


def main() -> None:
    results = []
    with TestClient(app) as client:
        for case_id, payload, expected_status, expected_files in cases():
            response = client.post(
                "/api/projects/upload",
                files={"file": (f"{case_id}.zip", payload, "application/zip")},
            )
            result = {"id": case_id, "status": response.status_code}
            if response.status_code != expected_status:
                raise AssertionError(f"{case_id}: status {response.status_code}, attendu {expected_status}: {response.text}")
            if expected_files is not None:
                data = response.json()
                if data["files"] != expected_files:
                    raise AssertionError(f"{case_id}: {data['files']} fichier(s), attendu {expected_files}")
                result["files"] = data["files"]
                deleted = client.delete(f"/api/projects/{data['id']}")
                if deleted.status_code != 200:
                    raise AssertionError(f"{case_id}: nettoyage impossible: {deleted.status_code}")
            results.append(result)
    print(json.dumps({"cases_total": len(results), "cases_measured": len(results), "details": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
