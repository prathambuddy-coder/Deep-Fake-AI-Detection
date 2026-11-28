"""
video_detector.py
-----------------
AI-Generated & Deepfake Video Detection Module

Analyses uploaded videos for signs of synthetic generation (Sora, Runway, Pika,
Kling, Luma, Veo, Stable Video Diffusion, etc.) or face-swap deepfakes
(DeepFaceLab, FaceFusion, Roop, SimSwap, etc.).

Detection signals:
  1. Binary & C2PA signatures     — scans container head + tail for generator tags
  2. Container/codec metadata     — inspects MP4/MOV/WebM/AVI boxes across head + tail
  3. Sampled frame AI analysis    — extracts frames via OpenCV and scores each frame
  4. Temporal flicker consistency — measures frame-to-frame shimmer & score variance
  5. Face-region artifact check   — compares face-box vs background sharpness/noise
                                    (catches face-swap deepfake blending seams)
  6. Audio track presence         — checks container for audio handler markers

Memory-safe: never loads an entire multi-hundred-MB video into RAM.
"""

import os
import io
import tempfile
from typing import Dict, Any, List

try:
    from PIL import Image
    _PIL_AVAILABLE = True
except ImportError:
    _PIL_AVAILABLE = False

try:
    import numpy as np
    _NUMPY_AVAILABLE = True
except ImportError:
    _NUMPY_AVAILABLE = False

from modules.ai_detection.image_detector import analyse_image

# ---------------------------------------------------------------------------
# AI & deepfake generator signatures
# ---------------------------------------------------------------------------
AI_VIDEO_SIGNATURES = [
    b"sora", b"runway", b"gen-3", b"gen3", b"gen-4", b"pika",
    b"kling", b"luma", b"dream machine", b"hailuo", b"minimax",
    b"veo", b"wan2", b"hunyuan", b"cogvideo", b"seedance",
    b"stable video", b"animatediff", b"modelscope", b"zeroscope",
    b"stable diffusion", b"midjourney", b"dall-e", b"adobe firefly",
    b"vidu", b"deface", b"facefusion", b"deepfacelab", b"roop",
    b"reface", b"faceswap", b"insightface", b"simswap",
    b"trainedalgorithmicmedia", b"c2pa",
]

CAMERA_BRAND_MARKERS = [
    b"apple", b"gopro", b"sony", b"canon", b"nikon",
    b"samsung", b"google", b"motorola", b"iphone", b"dji",
    b"pixel", b"xiaomi", b"oneplus",
]

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"}
FRAME_SAMPLE_COUNT = 6


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyse_video(file_path: str) -> Dict[str, Any]:
    """
    Analyse *file_path* and return an AI/deepfake probability result.
    """
    result: Dict[str, Any] = {
        "score": 0.0,
        "verdict": "UNCERTAIN",
        "confidence": "LOW",
        "signals": {},
        "ai_signatures": [],
        "frame_scores": [],
    }

    if not os.path.isfile(file_path):
        result["error"] = "File not found"
        return result

    if os.path.getsize(file_path) == 0:
        result["error"] = "File is empty"
        return result

    ext = os.path.splitext(file_path)[1].lower()
    if ext not in VIDEO_EXTENSIONS:
        result["error"] = "Not a supported video format"
        return result

    # Read bounded head (256 KB) + tail (512 KB) so MP4 moov/udta at EOF are captured
    sample_bytes = _read_head_and_tail(file_path, head_size=262144, tail_size=524288)

    ai_sigs = _find_ai_text_signatures(sample_bytes)
    sig_binary = bool(ai_sigs)
    sig_container = _check_container_metadata(sample_bytes, ext)
    sig_structure = _check_video_structure(sample_bytes, ext)
    sig_audio = _check_audio_presence(sample_bytes, ext)

    frame_analysis = _analyse_sampled_frames(file_path, ext)
    sig_frames = frame_analysis["mean_frame_score"]
    sig_temporal = frame_analysis["temporal_consistency"]
    sig_face = frame_analysis["face_artifact_score"]

    result["ai_signatures"] = ai_sigs
    result["frame_scores"] = frame_analysis["frame_scores"]
    result["signals"] = {
        "binary_ai_signature": sig_binary,
        "container_metadata_anomaly": round(sig_container, 3),
        "video_structure_anomaly": round(sig_structure, 3),
        "frame_ai_score": round(sig_frames, 3),
        "temporal_inconsistency": round(sig_temporal, 3),
        "face_boundary_anomaly": round(sig_face, 3),
        "audio_av_mismatch": round(sig_audio, 3),
    }

    weights = {
        "binary_ai_signature": 30,
        "container_metadata_anomaly": 12,
        "video_structure_anomaly": 8,
        "frame_ai_score": 22,
        "temporal_inconsistency": 12,
        "face_boundary_anomaly": 11,
        "audio_av_mismatch": 5,
    }

    total_weight = sum(weights.values())
    weighted_sum = 0.0
    for key, weight in weights.items():
        val = result["signals"].get(key)
        if isinstance(val, bool):
            weighted_sum += weight * (1.0 if val else 0.0)
        elif isinstance(val, (int, float)):
            weighted_sum += weight * float(val)

    score = max(0.0, min(100.0, (weighted_sum / total_weight) * 100.0))

    if ai_sigs:
        score = max(score, 88.0)

    result["score"] = round(score, 2)

    if score >= 80:
        result["verdict"] = "AI_GENERATED"
        result["confidence"] = "HIGH"
    elif score >= 60:
        result["verdict"] = "LIKELY_AI"
        result["confidence"] = "MEDIUM"
    elif score >= 40:
        result["verdict"] = "UNCERTAIN"
        result["confidence"] = "LOW"
    elif score >= 20:
        result["verdict"] = "LIKELY_REAL"
        result["confidence"] = "MEDIUM"
    else:
        result["verdict"] = "REAL"
        result["confidence"] = "HIGH"

    return result


# ---------------------------------------------------------------------------
# Signal implementations
# ---------------------------------------------------------------------------

def _read_head_and_tail(file_path: str, head_size: int, tail_size: int) -> bytes:
    """Read head + tail chunks without loading large videos into memory."""
    size = os.path.getsize(file_path)
    with open(file_path, "rb") as f:
        if size <= head_size + tail_size:
            return f.read()
        head = f.read(head_size)
        f.seek(size - tail_size)
        tail = f.read(tail_size)
        return head + tail


def _find_ai_text_signatures(raw_bytes: bytes) -> List[str]:
    lower = raw_bytes.lower()
    return [
        sig.decode("utf-8", errors="replace")
        for sig in AI_VIDEO_SIGNATURES
        if sig in lower
    ]


def _check_container_metadata(sample_bytes: bytes, ext: str) -> float:
    """Inspect MP4/MOV/WebM container boxes across head+tail bytes."""
    if ext not in {".mp4", ".mov", ".m4v"}:
        return 0.35

    score = 0.0
    lower = sample_bytes.lower()

    # Check for user-data / camera metadata boxes
    if b"udta" not in sample_bytes and b"meta" not in sample_bytes:
        score += 0.25

    # Generic Lavf (FFmpeg) encoder without camera brand is common in AI exports
    has_lavf = b"lavf" in lower
    has_camera_brand = any(brand in lower for brand in CAMERA_BRAND_MARKERS)

    if not has_camera_brand:
        score += 0.25
    if has_lavf and not has_camera_brand:
        score += 0.15

    return min(1.0, score)


def _check_video_structure(raw_bytes: bytes, ext: str) -> float:
    """Check for structural anomalies in container headers."""
    score = 0.0
    if ext == ".webm":
        if b"WritingApp" not in raw_bytes:
            score += 0.35
        if b"MuxingApp" not in raw_bytes:
            score += 0.20
    elif ext == ".avi":
        if b"JUNK" not in raw_bytes[:8192]:
            score += 0.25
    elif ext in {".mp4", ".mov"}:
        if b"moov" not in raw_bytes:
            score += 0.25
    return min(1.0, score)


def _check_audio_presence(raw_bytes: bytes, ext: str) -> float:
    """Many AI video generators output silent videos (no 'soun' / audio track)."""
    if ext in {".mp4", ".mov"}:
        return 0.10 if b"soun" in raw_bytes else 0.55
    if ext == ".webm":
        return 0.10 if (b"A_OPUS" in raw_bytes or b"A_VORBIS" in raw_bytes) else 0.50
    return 0.30


def _analyse_sampled_frames(file_path: str, ext: str) -> Dict[str, Any]:
    """
    Extract evenly spaced frames, score each with image_detector, and measure
    temporal consistency + deepfake face-swap boundary artifacts.
    """
    result = {
        "frame_scores": [],
        "mean_frame_score": 0.5,
        "temporal_consistency": 0.4,
        "face_artifact_score": 0.3,
    }

    frame_paths = _extract_frames(file_path, ext, FRAME_SAMPLE_COUNT)
    if not frame_paths:
        return result

    scores: List[float] = []
    face_anomalies: List[float] = []
    gray_arrays: List[Any] = []

    try:
        for fp in frame_paths:
            img_result = analyse_image(fp)
            if "error" not in img_result:
                scores.append(float(img_result.get("score", 50.0)))

            face_score = _check_face_swap_artifacts(fp)
            if face_score is not None:
                face_anomalies.append(face_score)

            if _PIL_AVAILABLE and _NUMPY_AVAILABLE:
                try:
                    with Image.open(fp) as im:
                        gray_arrays.append(np.array(im.convert("L").resize((128, 128)), dtype=np.float32))
                except Exception:
                    pass
    finally:
        for fp in frame_paths:
            try:
                os.remove(fp)
            except OSError:
                pass

    if scores:
        result["frame_scores"] = [round(s, 1) for s in scores]
        result["mean_frame_score"] = round((sum(scores) / len(scores)) / 100.0, 3)

    # Temporal flicker / consistency check across consecutive sampled frames
    if _NUMPY_AVAILABLE and len(gray_arrays) >= 2:
        diffs = [
            float(np.mean(np.abs(gray_arrays[i + 1] - gray_arrays[i])))
            for i in range(len(gray_arrays) - 1)
        ]
        diff_std = float(np.std(diffs))
        score_var = float(np.var(scores)) if len(scores) >= 2 else 25.0

        # Extremely uniform scores + abrupt frame jump variance → synthetic signal
        if score_var < 15.0 and diff_std > 12.0:
            result["temporal_consistency"] = 0.75
        elif score_var < 20.0:
            result["temporal_consistency"] = 0.55
        else:
            result["temporal_consistency"] = 0.25

    if face_anomalies:
        result["face_artifact_score"] = round(sum(face_anomalies) / len(face_anomalies), 3)

    return result


def _check_face_swap_artifacts(frame_path: str) -> float | None:
    """
    Detect faces using OpenCV Haar cascade and compare interior face sharpness
    against surrounding frame sharpness. Large discrepancy suggests face-swap
    blending or AI-generated facial smoothing.
    """
    if not _NUMPY_AVAILABLE:
        return None
    try:
        import cv2  # type: ignore
    except ImportError:
        return None

    try:
        cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if not os.path.exists(cascade_path):
            return None
        face_cascade = cv2.CascadeClassifier(cascade_path)
        img = cv2.imread(frame_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None

        faces = face_cascade.detectMultiScale(img, scaleFactor=1.15, minNeighbors=5, minSize=(48, 48))
        if len(faces) == 0:
            return None

        # Take largest detected face
        x, y, w, h = max(faces, key=lambda box: box[2] * box[3])
        face_roi = img[y:y + h, x:x + w]
        face_lap_var = float(cv2.Laplacian(face_roi, cv2.CV_64F).var())

        # Compare against outer frame (mask out face box)
        bg_mask = np.ones_like(img, dtype=bool)
        bg_mask[y:y + h, x:x + w] = False
        full_lap = cv2.Laplacian(img, cv2.CV_64F)
        bg_vals = full_lap[bg_mask]
        bg_lap_var = float(np.var(bg_vals)) if bg_vals.size > 0 else face_lap_var

        if bg_lap_var <= 1e-3:
            return 0.4

        ratio = face_lap_var / bg_lap_var
        # Over-smoothed swapped face (ratio < 0.35) or over-sharpened face (ratio > 4.0)
        if ratio < 0.35 or ratio > 4.0:
            return 0.75
        if ratio < 0.55 or ratio > 2.8:
            return 0.50
        return 0.15
    except Exception:
        return None


def _extract_frames(file_path: str, ext: str, count: int) -> List[str]:
    """Extract representative frames via OpenCV, falling back to bounded JPEG scan."""
    frames = _extract_frames_opencv(file_path, count)
    if frames:
        return frames
    if ext in {".mp4", ".mov", ".m4v"}:
        return _extract_frames_jpeg_scan(file_path, count)
    return []


def _extract_frames_opencv(file_path: str, count: int) -> List[str]:
    try:
        import cv2  # type: ignore
    except ImportError:
        return []

    cap = cv2.VideoCapture(file_path)
    if not cap.isOpened():
        return []

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames < 1:
        cap.release()
        return []

    start = max(0, int(total_frames * 0.05))
    end = max(start, min(total_frames - 1, int(total_frames * 0.95)))
    sample_count = min(count, max(1, end - start + 1))
    positions = [
        start + int((end - start) * i / max(sample_count - 1, 1))
        for i in range(sample_count)
    ]

    saved: List[str] = []
    for pos in positions:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ret, frame = cap.read()
        if not ret:
            continue
        fd, tmp = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)
        cv2.imwrite(tmp, frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        saved.append(tmp)

    cap.release()
    return saved


def _extract_frames_jpeg_scan(file_path: str, count: int, max_scan_bytes: int = 8 * 1024 * 1024) -> List[str]:
    """
    Bounded fallback JPEG frame scan (never loads >8 MB into memory).
    """
    if not _PIL_AVAILABLE:
        return []

    jpeg_soi = b"\xff\xd8\xff"
    jpeg_eoi = b"\xff\xd9"

    try:
        with open(file_path, "rb") as f:
            data = f.read(max_scan_bytes)
    except OSError:
        return []

    positions = []
    start = 0
    while True:
        pos = data.find(jpeg_soi, start)
        if pos == -1:
            break
        positions.append(pos)
        start = pos + 3
        if len(positions) > count * 10:
            break

    if not positions:
        return []

    step = max(1, len(positions) // count)
    picks = positions[::step][:count]

    saved: List[str] = []
    for pos in picks:
        end = data.find(jpeg_eoi, pos)
        if end == -1:
            continue
        try:
            img = Image.open(io.BytesIO(data[pos: end + 2]))
            if img.size[0] < 32 or img.size[1] < 32:
                continue
            fd, tmp = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            img.convert("RGB").save(tmp, format="JPEG", quality=90)
            saved.append(tmp)
        except Exception:
            continue

    return saved
