"""
test_hashing.py
-----------------
Unit tests for hashing.py

Owner: Vivek

Run with:
    pytest modules/hashing/test_hashing.py -v

Covers the scenarios called out in the project plan:
    - Original file
    - Modified file
    - Different file
    - Empty file
    - Large file
    - Store / retrieve / compare logic
"""

import os
import tempfile
import shutil
import pytest

try:
    # Works when run as part of the full package (e.g. from main.py / pytest at repo root)
    from modules.hashing.hashing import (
        generate_hash,
        store_hash,
        get_stored_hash,
        compare_hash,
        verify_file,
    )
except ImportError:
    # Fallback: running pytest directly inside modules/hashing/
    import sys
    import os as _os
    sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from hashing import (
        generate_hash,
        store_hash,
        get_stored_hash,
        compare_hash,
        verify_file,
    )


@pytest.fixture
def temp_dir():
    """Create a temporary working directory (acts as our data/ folder) for each test."""
    d = tempfile.mkdtemp()
    yield d
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def db_path(temp_dir):
    return os.path.join(temp_dir, "hash_database.csv")


def make_file(temp_dir, name, content=b"hello world"):
    path = os.path.join(temp_dir, name)
    with open(path, "wb") as f:
        f.write(content)
    return path


# ---------- generate_hash ----------

def test_same_file_same_hash(temp_dir):
    path = make_file(temp_dir, "a.txt", b"same content")
    assert generate_hash(path) == generate_hash(path)


def test_modified_file_different_hash(temp_dir):
    path = make_file(temp_dir, "a.txt", b"original content")
    original = generate_hash(path)

    with open(path, "wb") as f:
        f.write(b"modified content")

    modified = generate_hash(path)
    assert original != modified


def test_different_files_different_hash(temp_dir):
    path1 = make_file(temp_dir, "a.txt", b"content A")
    path2 = make_file(temp_dir, "b.txt", b"content B")
    assert generate_hash(path1) != generate_hash(path2)


def test_empty_file_hash(temp_dir):
    import hashlib
    path = make_file(temp_dir, "empty.txt", b"")
    h = generate_hash(path)
    # Known SHA-256 hash of an empty file
    assert h == hashlib.sha256(b"").hexdigest()


def test_large_file_hash(temp_dir):
    path = os.path.join(temp_dir, "large.bin")
    with open(path, "wb") as f:
        f.write(os.urandom(5 * 1024 * 1024))  # 5 MB
    h = generate_hash(path)
    assert len(h) == 64


def test_generate_hash_missing_file(temp_dir):
    with pytest.raises(FileNotFoundError):
        generate_hash(os.path.join(temp_dir, "does_not_exist.txt"))


# ---------- store_hash / get_stored_hash ----------

def test_store_and_get_hash(temp_dir, db_path):
    path = make_file(temp_dir, "a.txt")
    h = generate_hash(path)
    store_hash("001", h, filename="a.txt", db_path=db_path)

    stored = get_stored_hash("001", db_path=db_path)
    assert stored == h


def test_get_stored_hash_missing_id(db_path):
    assert get_stored_hash("does-not-exist", db_path=db_path) is None


def test_store_hash_updates_existing_record(temp_dir, db_path):
    path = make_file(temp_dir, "a.txt")
    h1 = generate_hash(path)
    store_hash("001", h1, filename="a.txt", db_path=db_path)

    h2 = "0" * 64  # fake new hash
    store_hash("001", h2, filename="a.txt", db_path=db_path)

    assert get_stored_hash("001", db_path=db_path) == h2


# ---------- compare_hash ----------

def test_compare_hash_match():
    h = "abc123"
    assert compare_hash(h, h) is True


def test_compare_hash_mismatch():
    assert compare_hash("abc123", "def456") is False


def test_compare_hash_case_insensitive():
    assert compare_hash("ABC123", "abc123") is True


def test_compare_hash_none_stored():
    assert compare_hash("abc123", None) is False


# ---------- verify_file (integration-style) ----------

def test_verify_file_authentic(temp_dir, db_path):
    path = make_file(temp_dir, "a.txt", b"trusted content")
    h = generate_hash(path)
    store_hash("001", h, filename="a.txt", db_path=db_path)

    result = verify_file(path, "001", db_path=db_path)
    assert result["hash_match"] is True
    assert result["status"] == "AUTHENTIC"


def test_verify_file_tampered(temp_dir, db_path):
    path = make_file(temp_dir, "a.txt", b"trusted content")
    h = generate_hash(path)
    store_hash("001", h, filename="a.txt", db_path=db_path)

    # tamper with the file after the original hash was stored
    with open(path, "wb") as f:
        f.write(b"tampered content")

    result = verify_file(path, "001", db_path=db_path)
    assert result["hash_match"] is False
    assert result["status"] == "TAMPERED"


def test_verify_file_no_record(temp_dir, db_path):
    path = make_file(temp_dir, "a.txt", b"content")
    result = verify_file(path, "999", db_path=db_path)
    assert result["stored_hash"] is None
    assert result["status"] == "NO_RECORD"
