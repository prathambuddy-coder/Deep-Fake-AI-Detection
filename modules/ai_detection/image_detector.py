"""
image_detector.py
-----------------
AI-Generated Image Detection Module

Analyses uploaded images using multiple forensic & metadata signals to estimate
whether an image was generated or manipulated by AI (Stable Diffusion, DALL-E,
Midjourney, Flux, Imagen, Firefly, GANs, etc.) rather than captured by a camera.

Detection signals (no external ML weights required):
  1. EXIF / Info metadata audit — checks camera EXIF (getexif) & PNG/XMP info
  2. Binary & C2PA signatures   — scans for generator tags & IPTC trainedAlgorithmicMedia
  3. File-structure anomalies   — JPEG APP1/thumbnail & PNG metadata chunks
  4. Noise floor uniformity     — isolates high-frequency sensor noise variance
  5. Error-Level Analysis (ELA) — JPEG recompression residual uniformity
  6. Colour-distribution audit  — palette density & channel variance
  7. Edge-coherence check       — Laplacian edge sharpness profile
  8. Frequency-domain (2D FFT)  — high-frequency spectrum roll-off check

Returns a probabilistic 0-100 AI score, confidence tier, and signal breakdown.
"""

import os
import io
from typing import Dict, Any, List

try:
    from PIL import Image, ImageFilter, ExifTags
    _PIL_AVAILABLE = True
except ImportError:
    _PIL_AVAILABLE = False

try:
    import numpy as np
    _NUMPY_AVAILABLE = True
except ImportError:
    _NUMPY_AVAILABLE = False


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
EXIF_CAMERA_TAGS = {
    "Make", "Model", "LensModel", "LensMake",
    "ExposureTime", "FNumber", "ISOSpeedRatings", "PhotographicSensitivity",
    "ShutterSpeedValue", "ApertureValue", "FocalLength",
    "DateTimeOriginal", "GPSInfo",
}

AI_GENERATOR_SIGNATURES = [
    b"stable diffusion", b"midjourney", b"dall-e", b"dalle",
    b"firefly", b"adobe firefly", b"imagen", b"kandinsky",
    b"wuerstchen", b"novelai", b"invokeai", b"automatic1111",
    b"comfyui", b"flux", b"black forest labs", b"ideogram",
    b"recraft", b"leonardo.ai", b"getimg", b"nightcafe",
    b"chatgpt", b"gpt-4o", b"bing image creator",
    b"trainedalgorithmicmedia", b"compositewithtrainedalgorithmicmedia",
    b"c2pa",
]

PNG_AI_INFO_KEYS = {"parameters", "prompt", "workflow", "dream", "sd-metadata"}

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyse_image(file_path: str) -> Dict[str, Any]:
    """
    Run all detection signals on *file_path* and return a combined result.

    Returns:
        {
          "score":         float  0-100 (higher = more likely AI-generated)
          "verdict":       str    "AI_GENERATED" | "LIKELY_AI" | "UNCERTAIN" |
                                  "LIKELY_REAL" | "REAL"
          "confidence":    str    "HIGH" | "MEDIUM" | "LOW"
          "signals":       dict   individual signal results
          "ai_signatures": list   any embedded generator/C2PA strings found
          "error":         str    present only if analysis failed
        }
    """
    result: Dict[str, Any] = {
        "score": 0.0,
        "verdict": "UNCERTAIN",
        "confidence": "LOW",
        "signals": {},
        "ai_signatures": [],
    }

    if not os.path.isfile(file_path):
        result["error"] = "File not found"
        return result

    if os.path.getsize(file_path) == 0:
        result["error"] = "File is empty"
        return result

    ext = os.path.splitext(file_path)[1].lower()
    if ext not in SUPPORTED_IMAGE_EXTENSIONS:
        result["error"] = "Not a supported image type"
        return result

    raw_sample = _read_sample_bytes(file_path)
    exif_score, info_sigs = _check_exif_and_info(file_path)
    binary_sigs = _find_ai_text_signatures(raw_sample)
    all_sigs = sorted(set(binary_sigs + info_sigs))

    sig_binary = bool(all_sigs)
    sig_struct = _check_file_structure(raw_sample, ext)
    sig_noise = _check_noise_uniformity(file_path)
    sig_ela = _check_ela(file_path, ext)
    sig_colour = _check_colour_distribution(file_path)
    sig_edge = _check_edge_coherence(file_path)
    sig_freq = _check_frequency_domain(file_path)

    result["ai_signatures"] = all_sigs
    result["signals"] = {
        "exif_missing_camera_data": round(exif_score, 3),
        "binary_ai_signature": sig_binary,
        "file_structure_anomaly": round(sig_struct, 3),
        "noise_uniformity": round(sig_noise, 3),
        "ela_inconsistency": round(sig_ela, 3),
        "colour_distribution": round(sig_colour, 3),
        "edge_coherence": round(sig_edge, 3),
        "frequency_anomaly": round(sig_freq, 3),
    }

    weights = {
        "exif_missing_camera_data": 18,
        "binary_ai_signature": 32,
        "file_structure_anomaly": 10,
        "noise_uniformity": 10,
        "ela_inconsistency": 10,
        "colour_distribution": 5,
        "edge_coherence": 5,
        "frequency_anomaly": 10,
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

    if all_sigs:
        # Explicit generator or C2PA trainedAlgorithmicMedia tag found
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

def _read_sample_bytes(file_path: str, max_bytes: int = 2 * 1024 * 1024) -> bytes:
    """Read file bytes up to *max_bytes* (head + tail for larger files)."""
    size = os.path.getsize(file_path)
    with open(file_path, "rb") as f:
        if size <= max_bytes:
            return f.read()
        half = max_bytes // 2
        head = f.read(half)
        f.seek(size - half)
        tail = f.read(half)
        return head + tail


def _check_exif_and_info(file_path: str) -> tuple[float, List[str]]:
    """
    Audit EXIF camera metadata and image info chunks (PNG tEXt, XMP, etc.).
    Returns (missing_camera_score 0.0-1.0, discovered_ai_signatures).
    """
    if not _PIL_AVAILABLE:
        return 0.5, []

    found_sigs: List[str] = []
    try:
        with Image.open(file_path) as img:
            # Inspect info dictionary (PNG parameters, XMP, Software, etc.)
            info_blob = " ".join(
                f"{k} {v}" for k, v in (img.info or {}).items()
                if isinstance(v, (str, bytes))
            ).lower()
            for key in PNG_AI_INFO_KEYS:
                if key in (k.lower() for k in (img.info or {})):
                    found_sigs.append(f"png:{key}")
            for sig in AI_GENERATOR_SIGNATURES:
                sig_str = sig.decode("utf-8", errors="ignore")
                if sig_str in info_blob:
                    found_sigs.append(sig_str)

            exif = img.getexif()
            if not exif:
                return 0.85, found_sigs

            tag_names = {
                ExifTags.TAGS.get(tag_id, str(tag_id))
                for tag_id in exif.keys()
            }
            # Also check Exif IFD sub-tags (0x8769) where exposure/lens live
            try:
                ifd = exif.get_ifd(0x8769)
                for tag_id in ifd.keys():
                    tag_names.add(ExifTags.TAGS.get(tag_id, str(tag_id)))
            except Exception:
                pass

            # Check Software / ImageDescription values for generator strings
            for tag_id in (0x0131, 0x010E, 0x013B):
                val = exif.get(tag_id)
                if isinstance(val, str):
                    val_lower = val.lower()
                    for sig in AI_GENERATOR_SIGNATURES:
                        sig_str = sig.decode("utf-8", errors="ignore")
                        if sig_str in val_lower:
                            found_sigs.append(sig_str)

            camera_hits = len(EXIF_CAMERA_TAGS & tag_names)
            exif_score = max(0.0, 0.85 - camera_hits * 0.12)
            return exif_score, found_sigs
    except Exception:
        return 0.5, found_sigs


def _find_ai_text_signatures(raw_bytes: bytes) -> List[str]:
    """Return list of distinct AI generator / C2PA strings found in bytes."""
    lower = raw_bytes.lower()
    return [
        sig.decode("utf-8", errors="replace")
        for sig in AI_GENERATOR_SIGNATURES
        if sig in lower
    ]


def _check_file_structure(raw_bytes: bytes, ext: str) -> float:
    """Check container structural markers for missing camera indicators."""
    score = 0.0
    if ext in {".jpg", ".jpeg"}:
        has_app1 = b"\xff\xe1" in raw_bytes[:1024]
        has_jfif = b"JFIF" in raw_bytes[:32]
        if not has_app1:
            score += 0.45
        if b"\xff\xd8\xff" not in raw_bytes[256:]:
            score += 0.20
        if not has_jfif and not has_app1:
            score += 0.15
    elif ext == ".png":
        has_text_chunk = b"tEXt" in raw_bytes or b"iTXt" in raw_bytes
        if not has_text_chunk:
            score += 0.35
    elif ext == ".webp":
        if b"EXIF" not in raw_bytes[:2048] and b"XMP " not in raw_bytes[:4096]:
            score += 0.40
    return min(1.0, score)


def _check_noise_uniformity(file_path: str) -> float:
    """Measure high-frequency residual noise variance."""
    if not (_PIL_AVAILABLE and _NUMPY_AVAILABLE):
        return 0.5
    try:
        with Image.open(file_path) as img:
            gray = img.convert("L").resize((256, 256))
            blurred = gray.filter(ImageFilter.GaussianBlur(radius=2))
            noise = np.array(gray, dtype=np.float32) - np.array(blurred, dtype=np.float32)

        std_dev = float(np.std(noise))
        if std_dev < 2.0:
            return 0.80
        if std_dev > 20.0:
            return 0.70
        if 3.0 <= std_dev <= 12.0:
            return 0.10
        return 0.40
    except Exception:
        return 0.5


def _check_ela(file_path: str, ext: str) -> float:
    """
    Error-Level Analysis (ELA): re-compress at quality=90 at native resolution
    (capped at 1024px max side) to preserve compression block residuals.
    """
    if not (_PIL_AVAILABLE and _NUMPY_AVAILABLE):
        return 0.5
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        return 0.5
    try:
        with Image.open(file_path) as orig:
            orig = orig.convert("RGB")
            if max(orig.size) > 1024:
                orig.thumbnail((1024, 1024))

            buf = io.BytesIO()
            orig.save(buf, format="JPEG", quality=90)
            buf.seek(0)
            with Image.open(buf) as recompressed:
                recompressed = recompressed.convert("RGB")
                diff = np.abs(
                    np.array(orig, dtype=np.float32)
                    - np.array(recompressed, dtype=np.float32)
                )

        mean_diff = float(np.mean(diff))
        std_diff = float(np.std(diff))

        if mean_diff < 2.5 and std_diff < 2.0:
            return 0.75
        if mean_diff < 5.0:
            return 0.45
        return 0.15
    except Exception:
        return 0.5


def _check_colour_distribution(file_path: str) -> float:
    """Check palette density and channel standard deviation."""
    if not (_PIL_AVAILABLE and _NUMPY_AVAILABLE):
        return 0.5
    try:
        with Image.open(file_path) as img:
            rgb = img.convert("RGB").resize((128, 128))
            arr = np.array(rgb, dtype=np.float32)

        pixels = arr.reshape(-1, 3)
        unique_count = len(np.unique(pixels.round(-1), axis=0))
        palette_ratio = unique_count / pixels.shape[0]
        channel_std = float(np.std(arr))

        if palette_ratio < 0.25:
            return 0.70
        if channel_std > 65.0:
            return 0.60
        return 0.20
    except Exception:
        return 0.5


def _check_edge_coherence(file_path: str) -> float:
    """Evaluate edge sharpness variance using a Laplacian edge filter."""
    if not (_PIL_AVAILABLE and _NUMPY_AVAILABLE):
        return 0.5
    try:
        with Image.open(file_path) as img:
            gray = img.convert("L").resize((256, 256))
            edges = gray.filter(ImageFilter.FIND_EDGES)
            arr = np.array(edges, dtype=np.float32)

        variance = float(np.var(arr))
        if variance > 800.0:
            return 0.65
        if variance < 20.0:
            return 0.70
        return 0.15
    except Exception:
        return 0.5


def _check_frequency_domain(file_path: str) -> float:
    """Analyse 2D FFT log-magnitude spectrum for high-frequency roll-off."""
    if not (_PIL_AVAILABLE and _NUMPY_AVAILABLE):
        return 0.5
    try:
        with Image.open(file_path) as img:
            gray = img.convert("L").resize((256, 256))
            arr = np.array(gray, dtype=np.float32)

        fft_mag = np.abs(np.fft.fftshift(np.fft.fft2(arr)))
        log_mag = np.log1p(fft_mag)

        h, w = log_mag.shape
        cy, cx = h // 2, w // 2
        y_grid, x_grid = np.ogrid[:h, :w]
        dist = np.sqrt((x_grid - cx) ** 2 + (y_grid - cy) ** 2)

        high_energy = float(np.sum(log_mag[dist >= 80]))
        total = float(np.sum(log_mag)) or 1.0
        hf_ratio = high_energy / total

        if hf_ratio < 0.05:
            return 0.70
        if hf_ratio < 0.10:
            return 0.45
        return 0.15
    except Exception:
        return 0.5
