"""
metadata.py
-----------
Owner: Yash

Stage 2 of the pipeline (per the project PPT):
    "Metadata & Rule-Based Checks"

This file is responsible ONLY for extracting metadata from an uploaded
file. It does not decide whether the file passes or fails any rule --
that decision belongs to rules.py. This file just answers:
"what do we know about this file?"
"""

import os

# Extensions this project treats as valid input, grouped by category.
VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
VALID_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"}
VALID_TEXT_EXTENSIONS = {".txt", ".doc", ".docx", ".pdf", ".csv", ".json", ".md", ".rtf"}

# Combined set of all supported extensions
ALL_VALID_EXTENSIONS = VALID_IMAGE_EXTENSIONS | VALID_VIDEO_EXTENSIONS | VALID_TEXT_EXTENSIONS


def get_file_extension(file_path):
    """
    Return the lowercase file extension, including the dot.
    e.g. "photo.JPG" -> ".jpg"
    """
    _, ext = os.path.splitext(file_path)
    return ext.lower()


def get_file_size(file_path):
    """
    Return file size in bytes.
    Raises FileNotFoundError if the file does not exist -- callers
    (rules.py / main.py) are expected to handle that.
    """
    return os.path.getsize(file_path)


def get_file_type(file_path):
    """
    Classifier based on extension.
    Returns "image", "video", "text", or "unknown".
    """
    ext = get_file_extension(file_path)
    if ext in VALID_IMAGE_EXTENSIONS:
        return "image"
    if ext in VALID_VIDEO_EXTENSIONS:
        return "video"
    if ext in VALID_TEXT_EXTENSIONS:
        return "text"
    return "unknown"


def get_file_metadata(file_path):
    """
    Main entry point for this file.

    Returns a dictionary describing the file. This is the object that
    gets passed into rules.apply_rules().

    Output shape:
    {
        "filename": "image1.jpg",
        "extension": ".jpg",
        "size": 245678,
        "file_type": "image",
        "exists": True
    }

    If the file does not exist, "exists" is False and size/type are
    set to safe defaults (0 / "unknown") rather than raising -- this
    keeps the pipeline from crashing on a bad upload, and lets
    rules.py decide how to fail gracefully.
    """
    filename = os.path.basename(file_path)

    if not os.path.exists(file_path):
        return {
            "filename": filename,
            "extension": get_file_extension(file_path),
            "size": 0,
            "file_type": "unknown",
            "exists": False,
        }

    return {
        "filename": filename,
        "extension": get_file_extension(file_path),
        "size": get_file_size(file_path),
        "file_type": get_file_type(file_path),
        "exists": True,
    }


if __name__ == "__main__":
    # Quick manual check: python metadata.py <path>
    import sys

    if len(sys.argv) > 1:
        print(get_file_metadata(sys.argv[1]))
    else:
        print("Usage: python metadata.py <file_path>")
