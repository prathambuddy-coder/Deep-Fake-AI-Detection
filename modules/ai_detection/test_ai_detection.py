"""
test_ai_detection.py
--------------------
Unit & Flask integration tests for AI image/video detection and deployment endpoints.
"""

import io
import os
import tempfile
import shutil
import pytest

from modules.ai_detection.detector import detect_ai_content
from modules.ai_detection.image_detector import analyse_image
from modules.ai_detection.video_detector import analyse_video


@pytest.fixture
def tmp_dir():
    d = tempfile.mkdtemp()
    yield d
    shutil.rmtree(d, ignore_errors=True)


def _make_jpeg(path: str, extra_bytes: bytes = b"") -> str:
    from PIL import Image
    img = Image.new("RGB", (64, 64), color=(120, 150, 180))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    with open(path, "wb") as f:
        f.write(buf.getvalue() + extra_bytes)
    return path


def _make_mp4(path: str, frames: int = 10) -> str:
    import cv2
    import numpy as np
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(path, fourcc, 10.0, (64, 64))
    for i in range(frames):
        frame = np.full((64, 64, 3), (i * 20) % 255, dtype=np.uint8)
        writer.write(frame)
    writer.release()
    return path


def test_image_detector_basic(tmp_dir):
    p = _make_jpeg(os.path.join(tmp_dir, "sample.jpg"))
    res = detect_ai_content(p)
    assert res["supported"] is True
    assert res["media_type"] == "image"
    assert 0.0 <= res["score"] <= 100.0
    assert res["verdict"] in {"AI_GENERATED", "LIKELY_AI", "UNCERTAIN", "LIKELY_REAL", "REAL"}


def test_image_detector_detects_ai_signature(tmp_dir):
    p = _make_jpeg(os.path.join(tmp_dir, "ai_gen.jpg"), b"Generated with Stable Diffusion ComfyUI")
    res = analyse_image(p)
    assert res["score"] >= 80.0
    assert res["verdict"] == "AI_GENERATED"
    assert "stable diffusion" in res["ai_signatures"]


def test_video_detector_basic(tmp_dir):
    p = _make_mp4(os.path.join(tmp_dir, "sample.mp4"))
    res = detect_ai_content(p)
    assert res["supported"] is True
    assert res["media_type"] == "video"
    assert 0.0 <= res["score"] <= 100.0
    assert len(res["frame_scores"]) > 0


def test_video_detector_detects_ai_signature(tmp_dir):
    p = _make_mp4(os.path.join(tmp_dir, "sora.mp4"))
    with open(p, "ab") as f:
        f.write(b"trainedAlgorithmicMedia Runway Gen-3")
    res = analyse_video(p)
    assert res["score"] >= 80.0
    assert res["verdict"] == "AI_GENERATED"
    assert any(s in res["ai_signatures"] for s in ("runway", "gen-3", "trainedalgorithmicmedia"))


def test_text_file_not_applicable(tmp_dir):
    p = os.path.join(tmp_dir, "notes.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write("sample text")
    res = detect_ai_content(p)
    assert res["supported"] is False
    assert res["verdict"] == "NOT_APPLICABLE"


def test_flask_endpoints_and_security(tmp_dir):
    from app import app
    app.config["TESTING"] = True
    app.config["ACTIVITY_DB"] = os.path.join(tmp_dir, "activity.sqlite3")
    app.config["HASH_STORE"] = os.path.join(tmp_dir, "hash_database.csv")
    app.config["OUTPUTS_DIR"] = os.path.join(tmp_dir, "outputs")
    app.config["UPLOAD_FOLDER"] = os.path.join(tmp_dir, "uploads")
    os.makedirs(app.config["OUTPUTS_DIR"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    client = app.test_client()

    # Health check & security headers
    h = client.get("/health")
    assert h.status_code == 200
    assert h.get_json()["status"] == "ok"
    assert h.headers.get("X-Content-Type-Options") == "nosniff"
    assert h.headers.get("X-Frame-Options") == "DENY"

    # Reject magic-byte spoofing (.jpg containing EXE bytes)
    spoof = client.post(
        "/upload",
        data={"file": (io.BytesIO(b"MZ\x90\x00spoofed"), "evil.jpg"), "action": "check"},
        content_type="multipart/form-data",
    )
    assert spoof.status_code == 400
    assert "error" in spoof.get_json()

    # Reject unsupported extension
    bad_ext = client.post(
        "/upload",
        data={"file": (io.BytesIO(b"echo hi"), "script.sh"), "action": "check"},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400

    # Valid JPEG upload + AI detection + report download
    jpg_path = _make_jpeg(os.path.join(tmp_dir, "valid.jpg"), b"Midjourney")
    with open(jpg_path, "rb") as f:
        resp = client.post(
            "/upload",
            data={"file": (f, "valid_test.jpg"), "action": "auto", "category": "image"},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["success"] is True
    assert payload["ai_detection"]["verdict"] == "AI_GENERATED"
    assert payload["report"]["txt_url"]
    assert payload["report"]["json_url"]

    # Download generated report
    dl = client.get(payload["report"]["txt_url"])
    assert dl.status_code == 200
    assert b"STAGE 6: AI & DEEPFAKE CONTENT ANALYSIS" in dl.data
    dl.close()

    # Valid MP4 upload
    mp4_path = _make_mp4(os.path.join(tmp_dir, "clip.mp4"))
    with open(mp4_path, "rb") as f:
        vresp = client.post(
            "/upload",
            data={"file": (f, "clip_test.mp4"), "action": "auto", "category": "video"},
            content_type="multipart/form-data",
        )
    assert vresp.status_code == 200
    vpayload = vresp.get_json()
    assert vpayload["ai_detection"]["media_type"] == "video"
    assert len(vpayload["ai_detection"]["frame_scores"]) > 0
