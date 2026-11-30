"""
hashing.py
-----------
SHA-256 based file integrity verification module.

Owner: Vivek
Part of: Deepfake / AI Content Integrity Detection Project

Workflow:
    File -> SHA-256 -> Current Hash -> Stored Hash -> Compare -> MATCH / NO MATCH
"""

import hashlib
import csv
import os
import tempfile
import threading

# Path to the CSV file acting as our simple hash database.
DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "hash_database.csv",
)

CSV_FIELDS = ["file_id", "filename", "original_hash"]

# Serialize read-modify-write operations on the CSV store inside a process
_DB_LOCK = threading.Lock()


def generate_hash(file_path):
    """
    Generate the SHA-256 hash of a file in fixed-size chunks.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def _read_database(db_path=DEFAULT_DB_PATH):
    """Read the hash database CSV into a list of dict rows."""
    if not os.path.isfile(db_path):
        return []
    with open(db_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _write_database(rows, db_path=DEFAULT_DB_PATH):
    """Atomically write a list of dict rows back to the hash database CSV."""
    db_dir = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(db_dir, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".hashdb_", suffix=".tmp", dir=db_dir)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row.get(k, "") for k in CSV_FIELDS})
        os.replace(tmp_path, db_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def store_hash(file_id, file_hash, filename=None, db_path=DEFAULT_DB_PATH):
    """
    Store a file's original hash without replacing an existing baseline.
    """
    new_row = {
        "file_id": str(file_id),
        "filename": filename or "",
        "original_hash": file_hash,
    }

    with _DB_LOCK:
        rows = _read_database(db_path)
        for row in rows:
            if row.get("file_id") == str(file_id):
                if row.get("original_hash") == file_hash:
                    return row
                raise ValueError("An original is already registered for this filename")

        rows.append(new_row)

        _write_database(rows, db_path)

    return new_row


def get_stored_hash(file_id, db_path=DEFAULT_DB_PATH):
    """Retrieve the stored hash for a given file_id, or None if not found."""
    with _DB_LOCK:
        rows = _read_database(db_path)
    for row in rows:
        if row.get("file_id") == str(file_id):
            return row.get("original_hash")
    return None


def compare_hash(current_hash, stored_hash):
    """Compare two hashes for equality (case-insensitive)."""
    if stored_hash is None:
        return False
    return current_hash.strip().lower() == stored_hash.strip().lower()


def verify_file(file_path, file_id, db_path=DEFAULT_DB_PATH):
    """
    Generate the current hash of file_path, look up the stored hash for
    file_id, compare them, and return a verification result.
    """
    current_hash = generate_hash(file_path)
    stored_hash = get_stored_hash(file_id, db_path)

    if stored_hash is None:
        status = "NO_RECORD"
        match = False
    else:
        match = compare_hash(current_hash, stored_hash)
        status = "AUTHENTIC" if match else "TAMPERED"

    return {
        "file_id": str(file_id),
        "current_hash": current_hash,
        "stored_hash": stored_hash,
        "hash_match": match,
        "status": status,
    }
