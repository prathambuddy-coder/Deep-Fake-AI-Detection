"""
rules.py
--------
Owner: Yash

This is the Discrete Mathematics core of Yash's module: PROPOSITIONAL LOGIC.

We define three propositions about an uploaded file's metadata:

    P = "file type is valid"        (True/False)
    Q = "file size is within limits" (True/False)
    R = "metadata is available"      (True/False)

And one compound proposition that decides the outcome:

    P ∧ Q ∧ R   -> PASS   (all conditions true)
    ¬P ∨ ¬Q ∨ ¬R -> FLAG  (at least one condition false)

This is a direct application of conjunction (AND), disjunction (OR),
and negation (NOT) -- the three basic logical connectives -- to a
real decision problem. Each check_* function below evaluates exactly
one proposition and returns a plain bool.
"""

from modules.logic.metadata import ALL_VALID_EXTENSIONS

# Rule thresholds -- kept as named constants so they're easy to explain
# in the report and easy to tune later.
MAX_FILE_SIZE_BYTES = 500 * 1024 * 1024  # 500 MB (increased for video support)
MIN_FILE_SIZE_BYTES = 1  # a 0-byte file cannot be a real file


def check_file_type(metadata):
    """
    Proposition P: "file type is valid"

    True if metadata["file_type"] is a recognized category (image, video, text)
    AND the extension is one we recognise. Returns False for unknown/unsupported types.
    """
    if not metadata.get("exists", False):
        return False
    return (
        metadata.get("file_type") in ("image", "video", "text")
        and metadata.get("extension") in ALL_VALID_EXTENSIONS
    )


def check_file_size(metadata):
    """
    Proposition Q: "file size is within limits"

    True if MIN_FILE_SIZE_BYTES <= size <= MAX_FILE_SIZE_BYTES.
    """
    if not metadata.get("exists", False):
        return False
    size = metadata.get("size", 0)
    return MIN_FILE_SIZE_BYTES <= size <= MAX_FILE_SIZE_BYTES


def check_metadata(metadata):
    """
    Proposition R: "metadata is available"

    True if the file exists and we were able to read a filename
    and extension for it (i.e. get_file_metadata did not fall back
    to the "missing file" defaults).
    """
    return (
        metadata.get("exists", False)
        and bool(metadata.get("filename"))
        and bool(metadata.get("extension"))
    )


def apply_rules(metadata):
    """
    Evaluates P, Q, R and combines them with logical AND to decide
    PASS / FLAG.

        overall = P ∧ Q ∧ R

    Returns:
    {
        "file_type": bool,   # P
        "file_size": bool,   # Q
        "metadata": bool,    # R
        "overall": bool,     # P ∧ Q ∧ R
        "verdict": "PASS" | "FLAG"
    }
    """
    p = check_file_type(metadata)
    q = check_file_size(metadata)
    r = check_metadata(metadata)

    overall = p and q and r  # P ∧ Q ∧ R

    return {
        "file_type": p,
        "file_size": q,
        "metadata": r,
        "overall": overall,
        "verdict": "PASS" if overall else "FLAG",
    }


if __name__ == "__main__":
    # Quick manual check
    from modules.logic.metadata import get_file_metadata
    import sys

    if len(sys.argv) > 1:
        m = get_file_metadata(sys.argv[1])
        print(m)
        print(apply_rules(m))
    else:
        print("Usage: python rules.py <file_path>")
