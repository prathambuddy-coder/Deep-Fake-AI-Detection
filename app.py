"""
app.py
------
DEEPFAKE & AI CONTENT DETECTION — Flask Web Application (Production-Ready)

Deployment-hardened Flask server with:
  - Secure file upload (safe filenames, extension whitelist, magic-byte validation)
  - AI-generated & deepfake content detection for images AND videos
  - Rate limiting (bounded in-process token bucket per IP)
  - Automatic upload cleanup & report retention pruning
  - JSON error responses for all HTTP error codes
  - Security headers on every response (CSP, X-Frame-Options, nosniff, etc.)
  - Environment configuration via .env / os.environ + ProxyFix support
  - WSGI compatible (Gunicorn on Linux/Docker, Waitress on Windows)

Run in development:
    python app.py

Run in production (Linux / Docker):
    gunicorn -c gunicorn_config.py app:app

Run in production (Windows):
    waitress-serve --host=0.0.0.0 --port=5000 app:app
"""

import sys
import os
import csv
import re
import time
import uuid
import sqlite3
import secrets
import threading
from contextlib import closing
from datetime import datetime

# ---------------------------------------------------------------------------
# Project root & .env loading
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
except ImportError:
    pass

from flask import (
    Flask, render_template, request, jsonify,
    send_from_directory, make_response,
)
from werkzeug.middleware.proxy_fix import ProxyFix

from modules.logic.metadata import get_file_metadata
from modules.logic.rules import apply_rules, MAX_FILE_SIZE_BYTES
from modules.hashing.hashing import generate_hash, store_hash, verify_file
from modules.report.report_generator import generate_report, determine_final_verdict
from modules.ai_detection.detector import detect_ai_content

# ---------------------------------------------------------------------------
# App & configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Support reverse proxies (Render, Railway, Nginx, Cloudflare) cleanly
_proxy_hops = int(os.environ.get("TRUST_PROXY", "1"))
if _proxy_hops > 0:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=_proxy_hops, x_proto=_proxy_hops, x_host=_proxy_hops)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_CONTENT_LENGTH", MAX_FILE_SIZE_BYTES))

UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(PROJECT_ROOT, "uploads"))
DATA_DIR      = os.environ.get("DATA_DIR", os.path.join(PROJECT_ROOT, "data"))
HASH_STORE    = os.path.join(DATA_DIR, "hash_database.csv")
OUTPUTS_DIR   = os.path.join(PROJECT_ROOT, "outputs")
ACTIVITY_DB   = os.path.join(DATA_DIR, "upload_activity.sqlite3")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUTS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["ACTIVITY_DB"]   = ACTIVITY_DB
app.config["HASH_STORE"]    = HASH_STORE
app.config["OUTPUTS_DIR"]   = OUTPUTS_DIR

REPORT_RETENTION_SECONDS = int(os.environ.get("REPORT_RETENTION_SECONDS", 24 * 3600))

# ---------------------------------------------------------------------------
# Allowed extensions & magic bytes (whitelist)
# ---------------------------------------------------------------------------
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv"}
ALLOWED_TEXT_EXTENSIONS  = {".txt", ".doc", ".docx", ".pdf", ".csv", ".json", ".md", ".rtf"}
ALL_ALLOWED_EXTENSIONS   = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS | ALLOWED_TEXT_EXTENSIONS

MAGIC_BYTES: dict = {
    ".jpg":  [(0, b"\xff\xd8\xff")],
    ".jpeg": [(0, b"\xff\xd8\xff")],
    ".png":  [(0, b"\x89PNG\r\n\x1a\n")],
    ".gif":  [(0, b"GIF87a"), (0, b"GIF89a")],
    ".webp": [(0, b"RIFF"), (8, b"WEBP")],
    ".bmp":  [(0, b"BM")],
    ".mp4":  [(4, b"ftyp")],
    ".mov":  [(4, b"ftyp"), (4, b"moov")],
    ".mkv":  [(0, b"\x1a\x45\xdf\xa3")],
    ".webm": [(0, b"\x1a\x45\xdf\xa3")],
    ".avi":  [(0, b"RIFF")],
    ".flv":  [(0, b"FLV")],
    ".wmv":  [(0, b"\x30\x26\xb2\x75")],
    ".pdf":  [(0, b"%PDF")],
}

# ---------------------------------------------------------------------------
# Rate limiting — bounded in-process token bucket per IP
# ---------------------------------------------------------------------------
_rate_lock = threading.Lock()
_rate_store: dict[str, dict] = {}

RATE_LIMIT_MAX_TOKENS  = int(os.environ.get("RATE_LIMIT_MAX_TOKENS", 20))
RATE_LIMIT_REFILL_RATE = int(os.environ.get("RATE_LIMIT_REFILL_RATE", 10))
RATE_LIMIT_WINDOW_SECS = 60
_RATE_STORE_MAX_ENTRIES = 1000


def _check_rate_limit(ip: str) -> bool:
    """Return True if the request is allowed, False if rate-limited."""
    now = time.monotonic()
    with _rate_lock:
        if len(_rate_store) > _RATE_STORE_MAX_ENTRIES:
            cutoff = now - (RATE_LIMIT_WINDOW_SECS * 5)
            stale = [k for k, v in _rate_store.items() if v["last"] < cutoff]
            for k in stale:
                del _rate_store[k]

        entry = _rate_store.get(ip)
        if entry is None:
            _rate_store[ip] = {"tokens": RATE_LIMIT_MAX_TOKENS - 1, "last": now}
            return True
        elapsed = now - entry["last"]
        refilled = elapsed / RATE_LIMIT_WINDOW_SECS * RATE_LIMIT_REFILL_RATE
        entry["tokens"] = min(RATE_LIMIT_MAX_TOKENS, entry["tokens"] + refilled)
        entry["last"] = now
        if entry["tokens"] < 1:
            return False
        entry["tokens"] -= 1
        return True


# ---------------------------------------------------------------------------
# Security helpers
# ---------------------------------------------------------------------------

def _safe_filename(filename: str) -> str:
    """Produce a collision-free, traversal-safe storage filename."""
    filename = os.path.basename(filename)
    filename = re.sub(r"[^\w.\-]", "_", filename).lstrip(".")
    stem, ext = os.path.splitext(filename)
    return f"{uuid.uuid4().hex}_{stem[:64]}{ext}"


def _clean_display_name(filename: str) -> str:
    """Sanitise user-provided filename for display and CSV/ID storage."""
    base = os.path.basename(filename or "").strip()
    base = re.sub(r"[\x00-\x1f\x7f]", "", base)
    # Prevent CSV formula injection when stored in hash_database.csv
    if base.startswith(("=", "+", "-", "@")):
        base = "_" + base
    return base[:180] or "uploaded_file"


def _validate_magic_bytes(file_path: str, ext: str) -> bool:
    """Confirm leading file bytes match declared extension (skip for 0-byte so rules.py flags it)."""
    if os.path.getsize(file_path) == 0:
        return True
    checks = MAGIC_BYTES.get(ext)
    if not checks:
        return True
    try:
        with open(file_path, "rb") as f:
            header = f.read(32)
        return any(header[offset: offset + len(magic)] == magic for offset, magic in checks)
    except OSError:
        return False


def _prune_old_reports():
    """Remove generated report_* files older than REPORT_RETENTION_SECONDS."""
    try:
        out_dir = app.config["OUTPUTS_DIR"]
        cutoff = time.time() - REPORT_RETENTION_SECONDS
        for name in os.listdir(out_dir):
            if name.startswith("report_") and (name.endswith(".txt") or name.endswith(".json")):
                full = os.path.join(out_dir, name)
                if os.path.isfile(full) and os.path.getmtime(full) < cutoff:
                    os.remove(full)
    except OSError:
        pass


def _add_security_headers(response):
    """Attach security headers to every HTTP response."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"]        = "DENY"
    response.headers["X-XSS-Protection"]       = "1; mode=block"
    response.headers["Referrer-Policy"]        = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"]     = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; "
        "media-src 'self' blob:; "
        "connect-src 'self';"
    )
    return response


app.after_request(_add_security_headers)


# ---------------------------------------------------------------------------
# Server-recorded file activity
# ---------------------------------------------------------------------------

def _upload_activity(db, digest: str, *, event_type=None, file_id="") -> dict:
    db.execute("""CREATE TABLE IF NOT EXISTS upload_events (
        digest TEXT NOT NULL, recorded_at TEXT NOT NULL,
        event_type TEXT NOT NULL DEFAULT 'upload',
        file_id TEXT NOT NULL DEFAULT ''
    )""")
    columns = {row[1] for row in db.execute("PRAGMA table_info(upload_events)")}
    if "event_type" not in columns:
        db.execute("ALTER TABLE upload_events ADD COLUMN event_type TEXT NOT NULL DEFAULT 'upload'")
    if "file_id" not in columns:
        db.execute("ALTER TABLE upload_events ADD COLUMN file_id TEXT NOT NULL DEFAULT ''")
    db.execute("CREATE INDEX IF NOT EXISTS events_by_file ON upload_events(digest, recorded_at)")
    if file_id and not event_type and not db.execute(
        "SELECT 1 FROM upload_events WHERE file_id=? AND digest=? LIMIT 1", (file_id, digest)
    ).fetchone():
        file_id = ""
    if event_type:
        db.execute("INSERT INTO upload_events(digest, recorded_at, event_type, file_id) VALUES (?, ?, ?, ?)",
                   (digest, datetime.now().astimezone().isoformat(), event_type, file_id))
    registered_rows = db.execute(
        "SELECT digest FROM upload_events WHERE file_id=? AND event_type='registered' ORDER BY rowid LIMIT 1",
        (file_id,),
    ).fetchone() if file_id else None
    baseline_digest = registered_rows[0] if registered_rows else digest
    rows = db.execute(
        "SELECT recorded_at, event_type, digest FROM upload_events WHERE file_id=? ORDER BY rowid",
        (file_id,),
    ).fetchall() if file_id else db.execute(
        "SELECT recorded_at, event_type, digest FROM upload_events WHERE digest=? ORDER BY rowid", (digest,)
    ).fetchall()
    events = [{"timestamp": row[0], "type": row[1], "digest": row[2]} for row in rows]
    legacy_count, legacy_first = 0, None
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sightings'").fetchone():
        legacy_count, legacy_first = db.execute(
            "SELECT COALESCE(SUM(uploads), 0), MIN(first_seen) FROM sightings WHERE digest=?",
            (digest,),
        ).fetchone()
    registration = next((i for i, event in enumerate(events) if event["type"] == "registered"), None)
    return {
        "fingerprint": baseline_digest if file_id and registered_rows else digest,
        "events": events,
        "legacy_uploads": legacy_count,
        "total_uploads": legacy_count + len(events),
        "after_registration": len(events) - registration - 1 if registration is not None else 0,
        "first_seen": next((event["timestamp"] for event in events if event["type"] == "registered"), None),
        "registered": bool(registered_rows) if file_id else any(event["type"] == "registered" for event in events),
    }


# ---------------------------------------------------------------------------
# Error handlers — always return JSON
# ---------------------------------------------------------------------------

def _json_error(message: str, status: int):
    return jsonify({"error": message, "status": status}), status


@app.errorhandler(400)
def bad_request(e):
    return _json_error("Bad request", 400)


@app.errorhandler(404)
def not_found(e):
    return _json_error("Resource not found", 404)


@app.errorhandler(405)
def method_not_allowed(e):
    return _json_error("Method not allowed", 405)


@app.errorhandler(413)
def request_entity_too_large(e):
    return _json_error(
        f"File too large. Maximum size is {app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024)} MB.",
        413,
    )


@app.errorhandler(429)
def too_many_requests(e):
    return _json_error("Too many requests. Please wait a moment and try again.", 429)


@app.errorhandler(500)
def internal_error(e):
    return _json_error("Internal server error. Please try again.", 500)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

def _asset_version() -> str:
    """Return a cache-busting version token derived from static asset mtimes."""
    mtimes = []
    for rel in ("static/js/app.js", "static/css/style.css"):
        p = os.path.join(PROJECT_ROOT, rel)
        try:
            mtimes.append(str(int(os.path.getmtime(p))))
        except OSError:
            pass
    return "-".join(mtimes) or "1"


@app.route("/")
def index():
    page = make_response(
        render_template(
            "index.html",
            max_file_bytes=app.config["MAX_CONTENT_LENGTH"],
            asset_v=_asset_version(),
        )
    )
    page.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return page


@app.route("/upload", methods=["POST"])
def upload_file():
    """
    Main analysis endpoint.

    Form fields:
        file     — the uploaded file (required)
        action   — "register" | "check" | "auto"  (default: "auto")
        category — "image" | "video" | "text" | "auto"  (default: "auto")
    """
    client_ip = request.remote_addr or "unknown"
    if not _check_rate_limit(client_ip):
        return _json_error("Rate limit exceeded. Please wait before uploading again.", 429)

    if "file" not in request.files:
        return _json_error("No file provided", 400)

    file = request.files["file"]
    if not file or not file.filename:
        return _json_error("No file selected", 400)

    action   = request.form.get("action",   "auto")
    category = request.form.get("category", "auto")

    if action not in {"register", "check", "auto"}:
        return _json_error("Invalid action. Use register, check, or auto.", 400)

    if category not in {"image", "video", "text", "auto"}:
        return _json_error("Invalid category. Use image, video, text, or auto.", 400)

    display_name = _clean_display_name(file.filename)
    original_ext = os.path.splitext(display_name)[1].lower()
    if original_ext not in ALL_ALLOWED_EXTENSIONS:
        return _json_error(
            f"File type '{original_ext or 'unknown'}' is not supported. "
            "Allowed: images, videos, text documents.", 400
        )

    safe_name = _safe_filename(display_name)
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)

    try:
        file.save(file_path)
    except OSError as exc:
        return _json_error(f"Could not save file: {exc}", 500)

    try:
        if not _validate_magic_bytes(file_path, original_ext):
            return _json_error(
                "File contents do not match the declared extension. "
                "The file may be corrupted or misnamed.", 400
            )

        # Step 1: Metadata
        metadata = get_file_metadata(file_path)
        metadata["filename"] = display_name

        if category != "auto" and metadata["exists"]:
            metadata["file_type"] = category

        # Step 2: Propositional logic rules
        logic_result = apply_rules(metadata)

        # Step 3: AI-content detection
        ai_result = detect_ai_content(file_path)

        # Step 4-6: Hash operations
        with closing(sqlite3.connect(app.config["ACTIVITY_DB"], timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            effective_action = action if logic_result["overall"] else "check"
            hash_result = _run_hash_action(file_path, display_name, effective_action)
            if hash_result["verdict"].startswith("Registered"):
                event_type = "registered"
            elif not hash_result["original_hash"]:
                event_type = "unregistered"
            else:
                event_type = "verified" if hash_result["match"] else "mismatch"
            activity = _upload_activity(db, hash_result["current_hash"],
                                        event_type=event_type, file_id=display_name)

        # Final verdict & downloadable report
        final_verdict = determine_final_verdict(logic_result, hash_result)

        report_txt_url  = None
        report_json_url = None
        try:
            _prune_old_reports()
            report_id   = uuid.uuid4().hex[:16]
            report_txt  = f"report_{report_id}.txt"
            report_json = f"report_{report_id}.json"
            generate_report(
                file_path=display_name,
                metadata=metadata,
                logic_result=logic_result,
                hash_result=hash_result,
                upload_activity=activity,
                save_path=os.path.join(app.config["OUTPUTS_DIR"], report_txt),
                ai_result=ai_result,
            )
            report_txt_url  = f"/outputs/{report_txt}"
            report_json_url = f"/outputs/{report_json}"
        except Exception:
            pass

        response_data = {
            "success":   True,
            "timestamp": datetime.now().isoformat(),
            "file": {
                "name":      display_name,
                "extension": metadata["extension"],
                "size":      metadata["size"],
                "type":      metadata["file_type"],
                "exists":    metadata["exists"],
                "category":  category if category != "auto" else metadata["file_type"],
            },
            "logic": {
                "P_file_type": logic_result["file_type"],
                "Q_file_size": logic_result["file_size"],
                "R_metadata":  logic_result["metadata"],
                "overall":     logic_result["overall"],
                "verdict":     logic_result["verdict"],
            },
            "hash": {
                "current":  hash_result.get("current_hash", ""),
                "original": hash_result.get("original_hash", ""),
                "match":    hash_result.get("match", False),
                "verdict":  hash_result.get("verdict", "Unknown"),
            },
            "ai_detection": {
                "supported":     ai_result.get("supported", False),
                "media_type":    ai_result.get("media_type", "unsupported"),
                "score":         ai_result.get("score", 0),
                "verdict":       ai_result.get("verdict", "NOT_APPLICABLE"),
                "confidence":    ai_result.get("confidence", "N/A"),
                "ai_signatures": ai_result.get("ai_signatures", []),
                "signals":       ai_result.get("signals", {}),
                "frame_scores":  ai_result.get("frame_scores", []),
                "error":         ai_result.get("error", ""),
            },
            "final_verdict":    final_verdict,
            "action_performed": action,
            "graph":            activity,
            "history_hash":     activity["fingerprint"],
            "report": {
                "txt_url":  report_txt_url,
                "json_url": report_json_url,
            },
        }

        return jsonify(response_data)

    except Exception:
        app.logger.exception("Unexpected error during analysis")
        return _json_error("Analysis failed due to an internal error. Please try again.", 500)

    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            pass


def _run_hash_action(file_path: str, file_id: str, action: str) -> dict:
    """Execute the requested hash action and return a normalised result dict."""
    hash_store = app.config["HASH_STORE"]
    res = verify_file(file_path, file_id, db_path=hash_store)
    if action in {"auto", "register"} and res["status"] == "NO_RECORD":
        h = res["current_hash"]
        store_hash(file_id, h, filename=file_id, db_path=hash_store)
        return {
            "filename":      file_id,
            "current_hash":  h,
            "original_hash": h,
            "match":         True,
            "verdict":       "Registered",
        }
    verdict = {"AUTHENTIC": "Authentic", "TAMPERED": "Tampered"}.get(res["status"], "Unknown")
    return {
        "filename":      file_id,
        "current_hash":  res["current_hash"],
        "original_hash": res["stored_hash"],
        "match":         res["hash_match"],
        "verdict":       verdict,
    }


# ---------------------------------------------------------------------------
# Supplementary endpoints
# ---------------------------------------------------------------------------

@app.get("/graph-data")
def get_graph_data():
    digest = request.args.get("hash", "").lower()
    if digest and not re.fullmatch(r"[a-f0-9]{64}", digest):
        return _json_error("Invalid fingerprint format", 400)
    file_id = request.args.get("file", "")
    with closing(sqlite3.connect(app.config["ACTIVITY_DB"], timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        return jsonify(_upload_activity(db, digest, file_id=file_id))


@app.get("/patient-zero-data")
def get_patient_zero_data():
    """
    Return Patient Zero propagation graph for a specific file.

    Query params:
        file  — filename (file_id) used during registration.
                If omitted, returns the static demo network from sharing_network.csv.
    """
    file_id = request.args.get("file", "").strip()

    # ── Dynamic: build from real upload_events ──────────────────────────────
    if file_id:
        try:
            with closing(sqlite3.connect(app.config["ACTIVITY_DB"], timeout=10)) as db:
                # Ensure table exists before querying
                db.execute("""CREATE TABLE IF NOT EXISTS upload_events (
                    digest TEXT NOT NULL, recorded_at TEXT NOT NULL,
                    event_type TEXT NOT NULL DEFAULT 'upload',
                    file_id TEXT NOT NULL DEFAULT ''
                )""")
                rows = db.execute(
                    "SELECT recorded_at, event_type, digest FROM upload_events "
                    "WHERE file_id=? ORDER BY rowid",
                    (file_id,),
                ).fetchall()
        except Exception as exc:
            app.logger.exception("Patient zero DB error")
            return jsonify({"error": str(exc), "nodes": [], "edges": [], "patient_zero": None}), 500

        if not rows:
            return jsonify({
                "nodes": [], "edges": [], "patient_zero": None,
                "all_sources": [], "num_users": 0, "num_connections": 0,
                "propagation_paths": {}, "file_id": file_id,
                "message": "No upload history found for this file.",
            })

        # Build a linear chain graph: Upload_1 → Upload_2 → Upload_3 …
        # Upload_1 (registered) = Patient Zero  (in-degree 0)
        # Each later upload = new recipient node connected from the previous
        EVENT_COLOUR = {
            "registered":   "registered",
            "verified":     "verified",
            "mismatch":     "mismatch",
            "unregistered": "unregistered",
        }
        nodes, edges, paths = [], [], {}
        for i, (ts, evt, digest) in enumerate(rows):
            label = f"Upload_{i + 1}"
            nodes.append({
                "id":             label,
                "in_degree":      0 if i == 0 else 1,
                "out_degree":     1 if i < len(rows) - 1 else 0,
                "is_patient_zero": i == 0,
                "event_type":     EVENT_COLOUR.get(evt, "upload"),
                "timestamp":      ts,
                "digest":         digest[:14] if digest else "",
            })
            if i > 0:
                edges.append({"from": f"Upload_{i}", "to": label})

        patient_zero = nodes[0]["id"] if nodes else None

        # BFS-style paths: each node's path starts from Upload_1
        for i in range(1, len(nodes)):
            chain = [f"Upload_{j + 1}" for j in range(i + 1)]
            paths[nodes[i]["id"]] = " → ".join(chain)

        return jsonify({
            "nodes":             nodes,
            "edges":             edges,
            "patient_zero":      patient_zero,
            "all_sources":       [patient_zero] if patient_zero else [],
            "num_users":         len(nodes),
            "num_connections":   len(edges),
            "propagation_paths": paths,
            "file_id":           file_id,
        })

    # ── Static fallback: demo sharing_network.csv ───────────────────────────
    try:
        from modules.graph.graph_analysis import analyze_network
        network_csv = os.path.join(DATA_DIR, "sharing_network.csv")
        if not os.path.exists(network_csv):
            return jsonify({"error": "No sharing network data found",
                            "nodes": [], "edges": [], "patient_zero": None})
        graph, result = analyze_network(network_csv)
        nodes = []
        for node in graph.nodes():
            d = result["degree_data"].get(node, {})
            nodes.append({
                "id":             node,
                "in_degree":      d.get("in_degree", 0),
                "out_degree":     d.get("out_degree", 0),
                "is_patient_zero": node in result["possible_sources"],
                "event_type":     "registered" if node in result["possible_sources"] else "verified",
            })
        edges = [{"from": u, "to": v} for u, v in graph.edges()]
        paths = {k: " → ".join(v) for k, v in result["propagation_paths"].items()}
        return jsonify({
            "nodes":             nodes,
            "edges":             edges,
            "patient_zero":      result["possible_sources"][0] if result["possible_sources"] else None,
            "all_sources":       result["possible_sources"],
            "num_users":         result["number_of_users"],
            "num_connections":   result["number_of_connections"],
            "propagation_paths": paths,
            "file_id":           "",
        })
    except Exception as exc:
        app.logger.exception("Patient zero static error")
        return jsonify({"error": str(exc), "nodes": [], "edges": [], "patient_zero": None}), 500


@app.route("/registered-files", methods=["GET"])
def get_registered_files():
    """Return list of registered baseline filenames."""
    try:
        hash_store = app.config["HASH_STORE"]
        if not os.path.exists(hash_store):
            return jsonify({"files": {}, "count": 0})
        files_dict = {}
        with open(hash_store, "r", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                files_dict[row["file_id"]] = {"filename": row.get("filename", "")}
        return jsonify({"files": files_dict, "count": len(files_dict)})
    except Exception:
        return jsonify({"files": {}, "count": 0})


@app.route("/health")
def health():
    """Health-check endpoint for load balancers / container orchestrators."""
    writable = (
        os.access(app.config["UPLOAD_FOLDER"], os.W_OK)
        and os.access(os.path.dirname(app.config["HASH_STORE"]), os.W_OK)
    )
    status_code = 200 if writable else 503
    return jsonify({
        "status":    "ok" if writable else "degraded",
        "storage":   "writable" if writable else "unavailable",
        "timestamp": datetime.now().isoformat(),
    }), status_code


@app.route("/outputs/<path:filename>")
def serve_output(filename):
    """Serve generated report files safely as attachments."""
    if not re.fullmatch(r"report_[a-f0-9]{16}\.(txt|json)", filename):
        return _json_error("Invalid report filename", 400)
    return send_from_directory(app.config["OUTPUTS_DIR"], filename, as_attachment=True)


# ---------------------------------------------------------------------------
# Entry point (development only)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    is_debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    port     = int(os.environ.get("PORT", 5000))

    print("\n  ========================================")
    print("  Deepfake & AI Detection — Web GUI")
    print(f"  Open: http://localhost:{port}")
    print(f"  Debug: {is_debug}")
    print("  ========================================\n")

    app.run(debug=is_debug, host="0.0.0.0", port=port)
