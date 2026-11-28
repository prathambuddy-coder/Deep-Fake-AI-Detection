"""
report_generator.py
-------------------
Stage 8-9 of the pipeline: "Integrity Verification" -> "Generate Final Report"

Aggregates results from:
    1. Propositional Logic (metadata validation)
    2. Modular Arithmetic (SHA-256 hash comparison)
    3. AI Content Detection (image & video forensic heuristics)
    4. Graph Theory (propagation analysis & Patient Zero)
"""

import os
import json
from datetime import datetime


def determine_final_verdict(logic_result, hash_result):
    """
    Combines the logic module verdict and hash comparison verdict
    into a single final integrity determination.

    Decision matrix:
        Logic PASS + Hash Authentic -> AUTHENTIC
        Logic PASS + Hash Unknown   -> UNVERIFIED (no baseline hash)
        Logic PASS + Hash Tampered  -> TAMPERED
        Logic FLAG + any            -> SUSPICIOUS (failed basic checks)
    """
    logic_verdict = logic_result.get("verdict", "FLAG")
    hash_verdict = hash_result.get("verdict", "Unknown")

    if logic_verdict == "FLAG":
        return "SUSPICIOUS"

    if hash_verdict == "Authentic":
        return "AUTHENTIC"
    elif hash_verdict == "Tampered":
        return "TAMPERED"
    else:
        return "UNVERIFIED"


def generate_report(file_path, metadata, logic_result, hash_result,
                    graph_result=None, save_path=None, upload_activity=None,
                    ai_result=None):
    """
    Generate a comprehensive analysis report and optionally save TXT + JSON.
    """
    final_verdict = determine_final_verdict(logic_result, hash_result)

    report = {
        "report_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "timestamp": datetime.now().isoformat(),
        "file_analyzed": os.path.basename(file_path),

        "metadata": {
            "filename": metadata.get("filename"),
            "extension": metadata.get("extension"),
            "size_bytes": metadata.get("size"),
            "file_type": metadata.get("file_type"),
            "exists": metadata.get("exists"),
        },

        "logic_analysis": {
            "P_file_type_valid": logic_result.get("file_type"),
            "Q_file_size_valid": logic_result.get("file_size"),
            "R_metadata_available": logic_result.get("metadata"),
            "overall_P_and_Q_and_R": logic_result.get("overall"),
            "verdict": logic_result.get("verdict"),
        },

        "hash_analysis": {
            "current_sha256": hash_result.get("current_hash"),
            "original_sha256": hash_result.get("original_hash"),
            "hashes_match": hash_result.get("match"),
            "verdict": hash_result.get("verdict"),
        },

        "final_verdict": final_verdict,
    }

    if ai_result is not None:
        report["ai_detection"] = {
            "supported": ai_result.get("supported", False),
            "media_type": ai_result.get("media_type", "unsupported"),
            "score": ai_result.get("score", 0.0),
            "verdict": ai_result.get("verdict", "NOT_APPLICABLE"),
            "confidence": ai_result.get("confidence", "N/A"),
            "ai_signatures": ai_result.get("ai_signatures", []),
            "signals": ai_result.get("signals", {}),
            "frame_scores": ai_result.get("frame_scores", []),
        }

    if graph_result:
        report["graph_analysis"] = {
            "total_users": graph_result.get("number_of_users"),
            "total_connections": graph_result.get("number_of_connections"),
            "patient_zero": graph_result.get("possible_sources", []),
            "degree_data": graph_result.get("degree_data"),
            "propagation_paths": {
                k: " -> ".join(v)
                for k, v in graph_result.get("propagation_paths", {}).items()
            },
        }

    if upload_activity is not None:
        report["upload_activity"] = upload_activity

    if save_path:
        _save_text_report(report, save_path)
        _save_json_report(report, save_path.replace(".txt", ".json"))

    return report


def _save_json_report(report, save_path):
    """Save report as a JSON file."""
    os.makedirs(os.path.dirname(os.path.abspath(save_path)), exist_ok=True)
    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)


def _save_text_report(report, save_path):
    """Save a human-readable text report."""
    os.makedirs(os.path.dirname(os.path.abspath(save_path)), exist_ok=True)

    lines = []
    lines.append("=" * 65)
    lines.append("       DEEPFAKE & AI DETECTION -- AUTHENTICITY REPORT")
    lines.append("=" * 65)
    lines.append(f"  Report ID : {report['report_id']}")
    lines.append(f"  Timestamp : {report['timestamp']}")
    lines.append(f"  File      : {report['file_analyzed']}")
    lines.append("")

    m = report["metadata"]
    lines.append("-" * 65)
    lines.append("  STAGE 1: FILE METADATA")
    lines.append("-" * 65)
    lines.append(f"  Filename  : {m['filename']}")
    lines.append(f"  Extension : {m['extension']}")
    lines.append(f"  Size      : {m['size_bytes']:,} bytes")
    lines.append(f"  Type      : {m['file_type']}")
    lines.append(f"  Exists    : {m['exists']}")
    lines.append("")

    la = report["logic_analysis"]
    lines.append("-" * 65)
    lines.append("  STAGE 2: PROPOSITIONAL LOGIC (Metadata Validation)")
    lines.append("-" * 65)
    lines.append(f"  P (file type valid)     : {'[Y] TRUE' if la['P_file_type_valid'] else '[X] FALSE'}")
    lines.append(f"  Q (file size valid)     : {'[Y] TRUE' if la['Q_file_size_valid'] else '[X] FALSE'}")
    lines.append(f"  R (metadata available)  : {'[Y] TRUE' if la['R_metadata_available'] else '[X] FALSE'}")
    lines.append(f"  P AND Q AND R           : {'[Y] TRUE' if la['overall_P_and_Q_and_R'] else '[X] FALSE'}")
    lines.append(f"  Verdict                 : {la['verdict']}")
    lines.append("")

    ha = report["hash_analysis"]
    lines.append("-" * 65)
    lines.append("  STAGE 3-5: SHA-256 HASH COMPARISON (Modular Arithmetic)")
    lines.append("-" * 65)
    lines.append(f"  Current SHA-256  : {ha['current_sha256']}")
    lines.append(f"  Original SHA-256 : {ha['original_sha256'] or 'N/A (not registered)'}")
    lines.append(f"  Hashes Match     : {'[Y] YES' if ha['hashes_match'] else '[X] NO'}")
    lines.append(f"  Verdict          : {ha['verdict']}")
    lines.append("")

    if "ai_detection" in report:
        ai = report["ai_detection"]
        lines.append("-" * 65)
        lines.append("  STAGE 6: AI & DEEPFAKE CONTENT ANALYSIS")
        lines.append("-" * 65)
        if ai.get("supported"):
            lines.append(f"  Media Type       : {ai['media_type']}")
            lines.append(f"  AI Score         : {ai['score']:.1f}%")
            lines.append(f"  AI Verdict       : {ai['verdict']} ({ai['confidence']} confidence)")
            if ai.get("ai_signatures"):
                lines.append(f"  AI Signatures    : {', '.join(ai['ai_signatures'])}")
            if ai.get("frame_scores"):
                lines.append(f"  Frame Scores     : {', '.join(f'{s:.1f}%' for s in ai['frame_scores'])}")
            for k, v in ai.get("signals", {}).items():
                lines.append(f"    - {k}: {v}")
        else:
            lines.append("  AI Detection     : Not applicable for this file type")
        lines.append("")

    if "upload_activity" in report:
        activity = report["upload_activity"]
        lines.append(f"  Observed browsers: {activity['total_browsers']} | Uploads: {activity['total_uploads']}")
        lines.append("")

    if "graph_analysis" in report:
        ga = report["graph_analysis"]
        lines.append("-" * 65)
        lines.append("  STAGE 7-8: GRAPH ANALYSIS (Propagation Network)")
        lines.append("-" * 65)
        lines.append(f"  Total Users       : {ga['total_users']}")
        lines.append(f"  Total Connections : {ga['total_connections']}")
        lines.append(f"  Patient Zero      : {', '.join(ga['patient_zero']) if ga['patient_zero'] else 'Unknown'}")
        if ga.get("propagation_paths"):
            lines.append("  Propagation Paths :")
            for target, path in ga["propagation_paths"].items():
                lines.append(f"    -> {target}: {path}")
        lines.append("")

    lines.append("=" * 65)
    verdict = report["final_verdict"]
    symbol = {"AUTHENTIC": "[PASS]", "TAMPERED": "[FAIL]", "SUSPICIOUS": "[WARN]"}.get(verdict, "[????]")
    lines.append(f"  INTEGRITY VERDICT: {symbol}  {verdict}  {symbol}")
    lines.append("=" * 65)
    lines.append("")

    text = "\n".join(lines)
    with open(save_path, "w", encoding="utf-8") as f:
        f.write(text)

    return text


def print_report(report):
    """Print a quick summary to the console."""
    print("\n" + "=" * 55)
    print("  DEEPFAKE & AI DETECTION -- QUICK SUMMARY")
    print("=" * 55)
    print(f"  File    : {report['file_analyzed']}")
    print(f"  Logic   : {report['logic_analysis']['verdict']}")
    print(f"  Hash    : {report['hash_analysis']['verdict']}")
    if "ai_detection" in report and report["ai_detection"].get("supported"):
        ai = report["ai_detection"]
        print(f"  AI Scan : {ai['verdict']} ({ai['score']:.1f}%, {ai['confidence']})")
    if "graph_analysis" in report:
        pz = report["graph_analysis"]["patient_zero"]
        print(f"  Patient Zero: {', '.join(pz) if pz else 'N/A'}")
    print("  --------------------------------------")
    print(f"  VERDICT : {report['final_verdict']}")
    print("=" * 55 + "\n")
