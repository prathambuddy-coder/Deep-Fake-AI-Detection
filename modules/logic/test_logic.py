"""
test_logic.py
-------------
Owner: Yash

Tests for metadata.py + rules.py.

Covers the required cases:
    - Valid image
    - Invalid extension
    - Very large file
    - Missing metadata (file doesn't exist)
    - Valid metadata
    - Invalid combination (mix of pass/fail propositions)

Run with:
    pytest modules/logic/test_logic.py -v
or directly:
    python -m modules.logic.test_logic
"""

import os
import tempfile

from modules.logic.metadata import get_file_metadata
from modules.logic.rules import (
    apply_rules,
    check_file_type,
    check_file_size,
    check_metadata,
    MAX_FILE_SIZE_BYTES,
)


# ---------- helpers ----------

def _make_temp_file(suffix, size_bytes):
    """Create a temp file of a given size and extension; returns its path."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(b"0" * size_bytes)
    return path


# ---------- valid file ----------

def test_valid_file():
    path = _make_temp_file(".jpg", 1024)  # 1 KB jpg
    try:
        metadata = get_file_metadata(path)
        result = apply_rules(metadata)

        assert result["file_type"] is True
        assert result["file_size"] is True
        assert result["metadata"] is True
        assert result["overall"] is True
        assert result["verdict"] == "PASS"
    finally:
        os.remove(path)


def test_valid_metadata():
    """Proposition R (metadata available) is True for a real file."""
    path = _make_temp_file(".png", 512)
    try:
        metadata = get_file_metadata(path)
        assert check_metadata(metadata) is True
        assert metadata["filename"] != ""
        assert metadata["extension"] == ".png"
    finally:
        os.remove(path)


# ---------- invalid extension ----------

def test_invalid_file_type():
    path = _make_temp_file(".exe", 1024)
    try:
        metadata = get_file_metadata(path)
        result = apply_rules(metadata)

        assert result["file_type"] is False  # P is False
        assert result["overall"] is False
        assert result["verdict"] == "FLAG"
    finally:
        os.remove(path)


# ---------- oversized file ----------

def test_invalid_file_size():
    # One byte over the limit
    path = _make_temp_file(".jpg", MAX_FILE_SIZE_BYTES + 1)
    try:
        metadata = get_file_metadata(path)
        result = apply_rules(metadata)

        assert result["file_size"] is False  # Q is False
        assert result["file_type"] is True   # P still True
        assert result["overall"] is False
        assert result["verdict"] == "FLAG"
    finally:
        os.remove(path)


# ---------- missing metadata (file does not exist) ----------

def test_missing_file_metadata():
    fake_path = os.path.join(tempfile.gettempdir(), "this_file_should_not_exist_12345.jpg")
    assert not os.path.exists(fake_path)

    metadata = get_file_metadata(fake_path)
    result = apply_rules(metadata)

    assert metadata["exists"] is False
    assert result["metadata"] is False  # R is False
    assert result["overall"] is False
    assert result["verdict"] == "FLAG"


# ---------- invalid combination (mixed truth values) ----------

def test_invalid_combination():
    """
    P = True  (valid extension)
    Q = False (empty file, below MIN_FILE_SIZE_BYTES)
    R = True  (metadata available)

    P ∧ Q ∧ R must be False because Q is False.
    """
    path = _make_temp_file(".jpg", 0)  # 0-byte file
    try:
        metadata = get_file_metadata(path)
        result = apply_rules(metadata)

        assert result["file_type"] is True
        assert result["file_size"] is False
        assert result["metadata"] is True
        assert result["overall"] is False
        assert result["verdict"] == "FLAG"
    finally:
        os.remove(path)


# ---------- direct proposition-level checks ----------

def test_check_file_type_direct():
    good = {"exists": True, "file_type": "image", "extension": ".jpg"}
    bad = {"exists": True, "file_type": "unknown", "extension": ".exe"}
    assert check_file_type(good) is True
    assert check_file_type(bad) is False


def test_check_file_size_direct():
    good = {"exists": True, "size": 100}
    too_big = {"exists": True, "size": MAX_FILE_SIZE_BYTES + 1}
    empty = {"exists": True, "size": 0}
    assert check_file_size(good) is True
    assert check_file_size(too_big) is False
    assert check_file_size(empty) is False


if __name__ == "__main__":
    # Allow running without pytest installed, for a quick sanity check.
    tests = [
        test_valid_file,
        test_valid_metadata,
        test_invalid_file_type,
        test_invalid_file_size,
        test_missing_file_metadata,
        test_invalid_combination,
        test_check_file_type_direct,
        test_check_file_size_direct,
    ]
    passed = 0
    for t in tests:
        t()
        passed += 1
        print(f"PASS: {t.__name__}")
    print(f"\n{passed}/{len(tests)} tests passed.")
