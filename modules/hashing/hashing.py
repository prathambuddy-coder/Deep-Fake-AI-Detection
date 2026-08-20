"""
hashing.py
-----------
SHA-256 based file integrity verification module.

Owner: Vivek
Part of: Deepfake / AI Content Integrity Detection Project

Workflow:
    File -> SHA-256 -> Current Hash -> Stored Hash -> Compare -> MATCH / NO MATCH

This module is responsible for:
    1. Generating a SHA-256 hash for a given file.
    2. Storing/reading hashes to/from a CSV "database" (data/hash_database.csv).
    3. Comparing a freshly generated hash against a stored one.
    4. Exposing a single high-level function (verify_file) that main.py
       (Pratham's integration layer) can call directly.
"""

import hashlib
import csv
import os

# Path to the CSV file acting as our simple hash database.
DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "hash_database.csv",
)

CSV_FIELDS = ["file_id", "filename", "original_hash"]


def generate_hash(file_path):
    """
    Generate the SHA-256 hash of a file.

    Reads the file in fixed-size chunks so it also works for large files
    without loading everything into memory at once.

    Args:
        file_path (str): Path to the file to hash.

    Returns:
        str: Hex digest of the SHA-256 hash.

    Raises:
        FileNotFoundError: if file_path does not exist.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def _read_database(db_path=DEFAULT_DB_PATH):
    """Read the hash database CSV into a list of dict rows."""
    if not os.path.isfile(db_path):
        return []
    with open(db_path, "r", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _write_database(rows, db_path=DEFAULT_DB_PATH):
    """Write a list of dict rows back to the hash database CSV."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with open(db_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def store_hash(file_id, file_hash, filename=None, db_path=DEFAULT_DB_PATH):
    """
    Store (or update) a file's hash in the hash database.

    Args:
        file_id (str): Unique identifier for the file (e.g. "001").
        file_hash (str): SHA-256 hex digest to store.
        filename (str, optional): Original filename, for readability.
        db_path (str): Path to the CSV database.

    Returns:
        dict: The row that was written.
    """
    rows = _read_database(db_path)
    updated = False
    new_row = {
        "file_id": str(file_id),
        "filename": filename or "",
        "original_hash": file_hash,
    }

    for row in rows:
        if row["file_id"] == str(file_id):
            row.update(new_row)
            updated = True
            break

    if not updated:
        rows.append(new_row)

    _write_database(rows, db_path)
    return new_row


def get_stored_hash(file_id, db_path=DEFAULT_DB_PATH):
    """
    Retrieve the stored hash for a given file_id.

    Args:
        file_id (str): Unique identifier for the file.
        db_path (str): Path to the CSV database.

    Returns:
        str or None: The stored SHA-256 hash, or None if not found.
    """
    rows = _read_database(db_path)
    for row in rows:
        if row["file_id"] == str(file_id):
            return row["original_hash"]
    return None


def compare_hash(current_hash, stored_hash):
    """
    Compare two hashes for equality.

    Args:
        current_hash (str): Newly generated hash.
        stored_hash (str): Previously stored hash.

    Returns:
        bool: True if they match, False otherwise (including if stored_hash
              is None, meaning no record was found).
    """
    if stored_hash is None:
        return False
    return current_hash.strip().lower() == stored_hash.strip().lower()


def verify_file(file_path, file_id, db_path=DEFAULT_DB_PATH):
    """
    High-level entry point used by main.py.

    Generates the current hash of file_path, looks up the stored hash for
    file_id, compares them, and returns a verification result.

    Args:
        file_path (str): Path to the file being verified.
        file_id (str): Identifier used to look up the stored hash.
        db_path (str): Path to the CSV database.

    Returns:
        dict: {
            "file_id": str,
            "current_hash": str,
            "stored_hash": str or None,
            "hash_match": bool,
            "status": "AUTHENTIC" | "TAMPERED" | "NO_RECORD"
        }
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


if __name__ == "__main__":
    # Simple manual smoke test when running this file directly.
    import tempfile

    with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
        tmp.write(b"hello world")
        tmp_path = tmp.name

    h = generate_hash(tmp_path)
    print("Generated hash:", h)

    store_hash("999", h, filename=os.path.basename(tmp_path), db_path="data/hash_database.csv")
    result = verify_file(tmp_path, "999", db_path="data/hash_database.csv")
    print("Verification result:", result)

    os.remove(tmp_path)
