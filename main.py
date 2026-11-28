"""
main.py
-------
DEEPFAKE AI DETECTION — Master Pipeline Orchestrator

This is the main entry point for the Deepfake Detection project.
It orchestrates the complete 9-step workflow:

    Step 1: Start
    Step 2: Upload Image / File
    Step 3: Metadata Validation (Propositional Logic)
    Step 4: Generate SHA-256 Hash (Modular Arithmetic)
    Step 5: Compare with Original Hash
    Step 6: Display Result (Authentic / Tampered)
    Step 7: Create User Sharing Graph (Graph Theory)
    Step 8: Analyze Network & Identify Patient Zero
    Step 9: Generate Final Report

Discrete Math in action:
    Logic → Modular Arithmetic (Hashing) → Graph Theory (Propagation)

Usage:
    python main.py check    <file_path>                    # Full analysis
    python main.py register <file_path>                    # Register original hash
    python main.py graph    [sharing_network.csv]          # Graph analysis only
    python main.py demo                                    # Run demo with sample data
"""

import sys
import os

# Ensure project root is in the Python path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from modules.logic.metadata import get_file_metadata
from modules.logic.rules import apply_rules
from modules.hashing.hashing import generate_hash, store_hash, verify_file
from modules.ai_detection.detector import detect_ai_content
from modules.graph.graph_analysis import analyze_network
from modules.report.report_generator import generate_report, print_report

# Default paths
DEFAULT_HASH_STORE = os.path.join(PROJECT_ROOT, "data", "hash_database.csv")
DEFAULT_NETWORK_CSV = os.path.join(PROJECT_ROOT, "data", "sharing_network.csv")
OUTPUTS_DIR = os.path.join(PROJECT_ROOT, "outputs")


def print_banner():
    """Print the application banner."""
    print()
    print("+===========================================================+")
    print("|         DEEPFAKE AI DETECTION SYSTEM v1.0                 |")
    print("|                                                           |")
    print("|   Discrete Math:  Logic -> Hashing -> Graph Theory        |")
    print("+===========================================================+")
    print()


def run_check(file_path, network_csv=None):
    """
    Run the complete detection pipeline on a file.

    Steps:
        1. Extract metadata
        2. Apply propositional logic rules (P ∧ Q ∧ R)
        3. Generate SHA-256 hash
        4. Compare with stored hash
        5. Display result
        6-7. Analyze sharing graph
        8-9. Generate report
    """
    print_banner()
    print(f"  Analyzing: {file_path}")
    print("-" * 59)

    # ── STAGE 1-2: Metadata & Propositional Logic ──────────────
    print("\n  [1/4] Extracting metadata...")
    metadata = get_file_metadata(file_path)
    print(f"        Filename  : {metadata['filename']}")
    print(f"        Extension : {metadata['extension']}")
    print(f"        Size      : {metadata['size']:,} bytes")
    print(f"        Type      : {metadata['file_type']}")
    print(f"        Exists    : {metadata['exists']}")

    print("\n  [2/4] Applying propositional logic rules...")
    logic_result = apply_rules(metadata)
    print(f"        P (file type valid)    : {logic_result['file_type']}")
    print(f"        Q (file size valid)    : {logic_result['file_size']}")
    print(f"        R (metadata available) : {logic_result['metadata']}")
    print(f"        P AND Q AND R          : {logic_result['overall']}")
    print(f"        Verdict                : {logic_result['verdict']}")

    # ── STAGE 3-5: SHA-256 Hash Comparison ─────────────────────
    print("\n  [3/4] Computing SHA-256 hash & comparing...")
    if metadata["exists"]:
        file_id = os.path.basename(file_path)
        res = verify_file(file_path, file_id, db_path=DEFAULT_HASH_STORE)
        verdict = res["status"] if res["status"] != "NO_RECORD" else "Unknown"
        if verdict == "AUTHENTIC": verdict = "Authentic"
        if verdict == "TAMPERED": verdict = "Tampered"
        hash_result = {
            "filename": file_id,
            "current_hash": res["current_hash"],
            "original_hash": res["stored_hash"],
            "match": res["hash_match"],
            "verdict": verdict,
        }
        print(f"        Current hash  : {hash_result['current_hash'][:32]}...")
        if hash_result["original_hash"]:
            print(f"        Original hash : {hash_result['original_hash'][:32]}...")
        else:
            print(f"        Original hash : Not registered")
        print(f"        Match         : {hash_result['match']}")
        print(f"        Verdict       : {hash_result['verdict']}")
    else:
        hash_result = {
            "filename": metadata["filename"],
            "current_hash": None,
            "original_hash": None,
            "match": False,
            "verdict": "Unknown",
        }
        print("        Skipped — file does not exist")

    # ── STAGE 5.5: AI Content Detection ────────────────────────
    ai_result = None
    if metadata["exists"]:
        print("\n  [AI]   Running AI & deepfake content detection...")
        ai_result = detect_ai_content(file_path)
        if ai_result.get("supported"):
            print(f"        Media Type    : {ai_result['media_type']}")
            print(f"        AI Score      : {ai_result['score']:.1f}%")
            print(f"        AI Verdict    : {ai_result['verdict']} ({ai_result['confidence']})")
            if ai_result.get("ai_signatures"):
                print(f"        AI Signatures : {', '.join(ai_result['ai_signatures'])}")
        else:
            print("        Skipped — AI detection applies to image and video files")

    # ── STAGE 6-8: Graph Analysis ──────────────────────────────
    print("\n  [4/4] Analyzing sharing network...")
    csv_path = network_csv or DEFAULT_NETWORK_CSV
    graph_result = None
    if os.path.exists(csv_path):
        graph, graph_result = analyze_network(csv_path, hash_result["current_hash"] or "")
        print(f"        Users          : {graph_result['number_of_users']}")
        print(f"        Connections    : {graph_result['number_of_connections']}")
        sources = graph_result["possible_sources"]
        print(f"        Patient Zero   : {', '.join(sources) if sources else 'Unknown'}")

        if graph_result.get("propagation_paths"):
            print("        Propagation    :")
            for target, path in graph_result["propagation_paths"].items():
                print(f"          -> {target}: {' -> '.join(path)}")

        # Save graph visualization
        try:
            from modules.graph.visualization import draw_graph
            graph_save = os.path.join(OUTPUTS_DIR, "sharing_network_graph.png")
            patient_zero = sources[0] if sources else None
            draw_graph(graph, patient_zero, save_path=graph_save)
        except Exception as e:
            print(f"        (Graph visualization skipped: {e})")
    else:
        print(f"        Network CSV not found: {csv_path}")

    # ── STAGE 9: Generate Final Report ─────────────────────────
    report_path = os.path.join(OUTPUTS_DIR, "analysis_report.txt")
    report = generate_report(
        file_path=file_path,
        metadata=metadata,
        logic_result=logic_result,
        hash_result=hash_result,
        graph_result=graph_result,
        save_path=report_path,
        ai_result=ai_result,
    )

    # Print summary
    print_report(report)

    return report


def run_register(file_path):
    """Register a file's hash as the 'original' baseline."""
    print_banner()
    print(f"  Registering: {file_path}")
    print("─" * 59)

    if not os.path.exists(file_path):
        print(f"\n  ERROR: File not found — {file_path}")
        return

    file_id = os.path.basename(file_path)
    h = generate_hash(file_path)
    result = store_hash(file_id, h, filename=file_id, db_path=DEFAULT_HASH_STORE)
    print(f"\n  ✓ File registered successfully!")
    print(f"    Filename : {result['filename']}")
    print(f"    SHA-256  : {result['original_hash']}")
    print(f"    Store    : {DEFAULT_HASH_STORE}")
    print()


def run_graph_only(csv_path=None):
    """Run only the graph analysis module."""
    print_banner()
    csv_path = csv_path or DEFAULT_NETWORK_CSV
    print(f"  Analyzing network: {csv_path}")
    print("─" * 59)

    if not os.path.exists(csv_path):
        print(f"\n  ERROR: CSV not found — {csv_path}")
        return

    graph, result = analyze_network(csv_path)

    print(f"\n  Users         : {result['number_of_users']}")
    print(f"  Connections   : {result['number_of_connections']}")

    print("\n  Degree Information:")
    for user, degree in result["degree_data"].items():
        print(f"    {user} → In: {degree['in_degree']}, Out: {degree['out_degree']}")

    sources = result["possible_sources"]
    print(f"\n  Patient Zero  : {', '.join(sources) if sources else 'Unknown'}")

    if result.get("propagation_paths"):
        print("\n  Propagation Paths:")
        for target, path in result["propagation_paths"].items():
            print(f"    -> {target}: {' -> '.join(path)}")

    # Save visualization
    try:
        from modules.graph.visualization import draw_graph
        graph_save = os.path.join(OUTPUTS_DIR, "sharing_network_graph.png")
        patient_zero = sources[0] if sources else None
        draw_graph(graph, patient_zero, save_path=graph_save)
    except Exception as e:
        print(f"\n  (Graph visualization skipped: {e})")

    print()


def run_demo():
    """Run a demonstration with sample data."""
    print_banner()
    print("  Running DEMO mode...")
    print("-" * 59)

    # Create a sample test file
    import tempfile
    demo_dir = os.path.join(OUTPUTS_DIR, "demo")
    os.makedirs(demo_dir, exist_ok=True)

    demo_file = os.path.join(demo_dir, "sample_image.jpg")
    with open(demo_file, "wb") as f:
        f.write(b"\xff\xd8\xff\xe0" + b"\x00" * 1020)  # Fake JPEG header + padding

    print(f"\n  Created demo file: {demo_file}")

    # Step 1: Register the original
    print("\n  -- STEP 1: Register as original --")
    file_id = os.path.basename(demo_file)
    h = generate_hash(demo_file)
    reg_result = store_hash(file_id, h, filename=file_id, db_path=DEFAULT_HASH_STORE)
    print(f"  Registered: {reg_result['filename']}")
    print(f"  Hash: {reg_result['original_hash'][:32]}...")

    # Step 2: Check the unmodified file (should be Authentic)
    print("\n  -- STEP 2: Check unmodified file --")
    report = run_check(demo_file)

    # Step 3: Tamper with the file and re-check
    print("\n  -- STEP 3: Tampering with file... --")
    tampered_file = os.path.join(demo_dir, "sample_image.jpg")
    with open(tampered_file, "wb") as f:
        f.write(b"\xff\xd8\xff\xe0" + b"\xff" * 1020)  # Different content
    print(f"  Modified: {tampered_file}")

    print("\n  -- STEP 4: Check tampered file --")
    report = run_check(tampered_file)

    print("\n  Demo complete! Check the 'outputs/' folder for reports.")
    print()


def print_usage():
    """Print usage instructions."""
    print_banner()
    print("  Usage:")
    print("    python main.py check    <file_path>             Full analysis")
    print("    python main.py register <file_path>             Register original hash")
    print("    python main.py graph    [sharing_network.csv]   Graph analysis only")
    print("    python main.py demo                             Run demo")
    print()
    print("  Workflow:")
    print("    1. Register original files:  python main.py register photo.jpg")
    print("    2. Check files later:        python main.py check photo.jpg")
    print("    3. View network graph:       python main.py graph")
    print()


if __name__ == "__main__":
    os.makedirs(OUTPUTS_DIR, exist_ok=True)

    if len(sys.argv) < 2:
        print_usage()
        sys.exit(0)

    command = sys.argv[1].lower()

    if command == "check" and len(sys.argv) >= 3:
        run_check(sys.argv[2])
    elif command == "register" and len(sys.argv) >= 3:
        run_register(sys.argv[2])
    elif command == "graph":
        csv = sys.argv[2] if len(sys.argv) >= 3 else None
        run_graph_only(csv)
    elif command == "demo":
        run_demo()
    else:
        print_usage()
