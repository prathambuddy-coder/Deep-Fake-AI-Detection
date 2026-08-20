"""
app.py
------
DEEPFAKE AI DETECTION — Flask Web Application

Premium web-based GUI for the deepfake detection pipeline.
Supports three file categories: Images, Videos, and Text.

Run with:
    python app.py
Then open: http://localhost:5000
"""

import sys
import os
import json
from datetime import datetime

# Ensure project root is in Python path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from flask import Flask, render_template, request, jsonify, send_from_directory

from modules.logic.metadata import get_file_metadata
from modules.logic.rules import apply_rules
from modules.hashing.hashing import generate_hash, store_hash, verify_file
from modules.graph.graph_analysis import analyze_network
from modules.report.report_generator import generate_report, determine_final_verdict

app = Flask(__name__)

# Configuration
UPLOAD_FOLDER = os.path.join(PROJECT_ROOT, "uploads")
HASH_STORE = os.path.join(PROJECT_ROOT, "data", "hash_database.csv")
NETWORK_CSV = os.path.join(PROJECT_ROOT, "data", "sharing_network.csv")
OUTPUTS_DIR = os.path.join(PROJECT_ROOT, "outputs")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUTS_DIR, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB max


@app.route("/")
def index():
    """Serve the main page."""
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_file():
    """
    Handle file upload and run the complete detection pipeline.
    Accepts: file + action (register / check / auto)
    """
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    action = request.form.get("action", "auto")
    category = request.form.get("category", "auto")

    # Save the uploaded file
    filename = file.filename
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(file_path)

    # Step 1: Extract metadata
    metadata = get_file_metadata(file_path)

    # Override category if user specified
    if category != "auto" and metadata["exists"]:
        metadata["file_type"] = category

    # Step 2: Apply propositional logic rules
    logic_result = apply_rules(metadata)

    # Step 3-5: Hash operations
    file_id = filename
    if action == "register":
        h = generate_hash(file_path)
        store_hash(file_id, h, filename=filename, db_path=HASH_STORE)
        hash_result = {
            "filename": filename,
            "current_hash": h,
            "original_hash": h,
            "match": True,
            "verdict": "Registered",
        }
    elif action == "check":
        res = verify_file(file_path, file_id, db_path=HASH_STORE)
        verdict = res["status"] if res["status"] != "NO_RECORD" else "Unknown"
        if verdict == "AUTHENTIC": verdict = "Match"
        if verdict == "TAMPERED": verdict = "Tampered"
        hash_result = {
            "filename": filename,
            "current_hash": res["current_hash"],
            "original_hash": res["stored_hash"],
            "match": res["hash_match"],
            "verdict": verdict,
        }
    else:  # auto — register if unknown, check if known
        res = verify_file(file_path, file_id, db_path=HASH_STORE)
        if res["status"] == "NO_RECORD":
            h = res["current_hash"]
            store_hash(file_id, h, filename=filename, db_path=HASH_STORE)
            hash_result = {
                "filename": filename,
                "current_hash": h,
                "original_hash": h,
                "match": True,
                "verdict": "Registered (first upload)",
            }
        else:
            verdict = "Match" if res["status"] == "AUTHENTIC" else "Tampered"
            hash_result = {
                "filename": filename,
                "current_hash": res["current_hash"],
                "original_hash": res["stored_hash"],
                "match": res["hash_match"],
                "verdict": verdict,
            }

    # Step 6-7: Graph analysis
    graph_result = None
    if os.path.exists(NETWORK_CSV):
        try:
            graph, graph_result = analyze_network(NETWORK_CSV)
        except Exception:
            pass

    # Step 8-9: Final verdict & report
    final_verdict = determine_final_verdict(logic_result, hash_result)

    # Build response
    response = {
        "success": True,
        "timestamp": datetime.now().isoformat(),
        "file": {
            "name": metadata["filename"],
            "extension": metadata["extension"],
            "size": metadata["size"],
            "type": metadata["file_type"],
            "exists": metadata["exists"],
            "category": category if category != "auto" else metadata["file_type"],
        },
        "logic": {
            "P_file_type": logic_result["file_type"],
            "Q_file_size": logic_result["file_size"],
            "R_metadata": logic_result["metadata"],
            "overall": logic_result["overall"],
            "verdict": logic_result["verdict"],
        },
        "hash": {
            "current": hash_result.get("current_hash", ""),
            "original": hash_result.get("original_hash", ""),
            "match": hash_result.get("match", False),
            "verdict": hash_result.get("verdict", "Unknown"),
        },
        "final_verdict": final_verdict,
        "action_performed": action,
    }

    # Add graph data if available
    if graph_result:
        response["graph"] = {
            "users": graph_result["number_of_users"],
            "connections": graph_result["number_of_connections"],
            "patient_zero": graph_result["possible_sources"],
            "degree_data": graph_result["degree_data"],
            "propagation_paths": {
                k: " -> ".join(v)
                for k, v in graph_result.get("propagation_paths", {}).items()
            },
        }

    # Save report
    try:
        report_path = os.path.join(OUTPUTS_DIR, "analysis_report.txt")
        generate_report(
            file_path=file_path,
            metadata=metadata,
            logic_result=logic_result,
            hash_result=hash_result,
            graph_result=graph_result,
            save_path=report_path,
        )
    except Exception:
        pass

    return jsonify(response)


@app.route("/graph-data", methods=["GET"])
def get_graph_data():
    """Return graph analysis data for visualization."""
    if not os.path.exists(NETWORK_CSV):
        return jsonify({"error": "No network data found"}), 404

    try:
        graph, result = analyze_network(NETWORK_CSV)

        nodes = []
        for node in graph.nodes():
            nodes.append({
                "id": node,
                "in_degree": graph.in_degree(node),
                "out_degree": graph.out_degree(node),
                "is_source": graph.in_degree(node) == 0 and graph.out_degree(node) > 0,
            })

        edges = []
        for u, v in graph.edges():
            edges.append({"source": u, "target": v})

        return jsonify({
            "nodes": nodes,
            "edges": edges,
            "patient_zero": result["possible_sources"],
            "total_users": result["number_of_users"],
            "total_connections": result["number_of_connections"],
            "propagation_paths": {
                k: " -> ".join(v)
                for k, v in result.get("propagation_paths", {}).items()
            },
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/registered-files", methods=["GET"])
def get_registered_files():
    """Return list of registered files from the hash store."""
    try:
        if os.path.exists(HASH_STORE):
            import csv
            files_dict = {}
            with open(HASH_STORE, "r", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    files_dict[row["file_id"]] = {
                        "filename": row["filename"],
                        "hash": row["original_hash"]
                    }
            return jsonify({"files": files_dict})
        return jsonify({"files": {}})
    except Exception:
        return jsonify({"files": {}})


@app.route("/outputs/<path:filename>")
def serve_output(filename):
    """Serve output files (graphs, reports)."""
    return send_from_directory(OUTPUTS_DIR, filename)


if __name__ == "__main__":
    print("\n  ========================================")
    print("  Deepfake Detection — Web GUI")
    print("  Open: http://localhost:5000")
    print("  ========================================\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
