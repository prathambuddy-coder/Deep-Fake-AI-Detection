"""
detector.py
-----------
Unified AI Content Detection Entry Point.

Routes to the correct specialised detector based on file type.
"""

import os
from typing import Dict, Any

from modules.ai_detection.image_detector import analyse_image
from modules.ai_detection.video_detector import analyse_video

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"}


def detect_ai_content(file_path: str) -> Dict[str, Any]:
    """
    Detect whether *file_path* is AI-generated content.

    Returns a unified result dict:
        {
          "supported":    bool   — False if file type not supported
          "media_type":   str    — "image" | "video" | "unsupported"
          "score":        float  0–100
          "verdict":      str
          "confidence":   str
          "signals":      dict
          "ai_signatures": list
          "frame_scores": list   (video only)
          "error":        str    (only on failure)
        }
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext in IMAGE_EXTENSIONS:
        result = analyse_image(file_path)
        result["media_type"] = "image"
        result["supported"]  = True
        return result

    elif ext in VIDEO_EXTENSIONS:
        result = analyse_video(file_path)
        result["media_type"] = "video"
        result["supported"]  = True
        return result

    else:
        return {
            "supported":     False,
            "media_type":    "unsupported",
            "score":         0.0,
            "verdict":       "NOT_APPLICABLE",
            "confidence":    "N/A",
            "signals":       {},
            "ai_signatures": [],
        }
