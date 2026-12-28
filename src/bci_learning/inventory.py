"""Validate a local, independently acquired v1 session inventory without reading outcomes."""

import csv
import hashlib
import re
from collections import defaultdict
from pathlib import Path


def sessions(root):
    paths = defaultdict(dict)
    seen = set()
    for file in Path(root).rglob("*_Session_*.mat"):
        m = re.fullmatch(r"(S[1-9][0-9]*)_Session_([1-9][0-9]*)\.mat", file.name)
        if not m or not file.is_file():
            raise ValueError("Unexpected session name or type")
        person, k = m.groups()
        identity = file.stat()
        key = (identity.st_dev, identity.st_ino)
        if int(k) in paths[person] or (identity.st_ino and key in seen):
            raise ValueError("Duplicate session or file alias")
        seen.add(key)
        paths[person][int(k)] = file
    if len(paths) != 62 or sum(map(len, paths.values())) != 598:
        raise ValueError("Expected complete version 1 (598 sessions)")
    if any(sorted(v) != list(range(1, len(v) + 1)) for v in paths.values()):
        raise ValueError("Non-contiguous visit numbering")
    return paths


def verify_files(files, manifest):
    """Require a bijection with a trusted receipt. Do not generate it on this pass."""
    sources = {file.name: file for file in files}
    if not sources or len(sources) != len(files):
        raise ValueError("Empty or duplicate source names")
    with Path(manifest).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["name", "size", "sha256"]:
            raise ValueError("Expected CSV columns name,size,sha256")
        for row in reader:
            name = row["name"]
            if None in row or name not in sources:
                raise ValueError("Duplicate or unexpected receipt entry")
            path = sources.pop(name)
            if str(path.stat().st_size) != row["size"] or not row["sha256"]:
                raise ValueError("Incorrect size or missing digest")
            with path.open("rb") as f:
                if (
                    hashlib.file_digest(f, "sha256").hexdigest()
                    != row["sha256"].lower()
                ):
                    raise ValueError("Session digest mismatch")
    if sources:
        raise ValueError("Missing receipt entries")


def inventory(raw, checksums=None):
    paths = sessions(raw)
    files = [item for person in paths.values() for item in person.values()]
    if checksums:
        verify_files(files, checksums)
    print(
        f"People {len(paths)}, sessions {len(files)}, "
        f"SHA-256 verified {len(files) if checksums else 0}. Outcomes not inspected."
    )
