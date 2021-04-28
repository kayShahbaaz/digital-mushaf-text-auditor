# Digital Mushaf Text Auditor — Main Execution Orchestrator
#
# Execution: python3 src/integrity_checker.py
#
# Pipeline:
#   1. Load configuration (config/validation_rules.json)
#   2. Stream source file line-by-line (data/raw_source_mushaf.txt)
#   3. Run three validation rules per Surah:
#        Rule 01 — Bismillah Metadata Check
#        Rule 02 — Verse Sequence Continuity Check
#        Rule 03 — Volumetric (Total Verse Count) Check
#   4. Write timestamped log entries to logs/audit_execution.log
#   5. Write formal audit report to reports/final_audit_summary.txt


import os
import sys
import json
import datetime

# ---------------------------------------------------------------------------
# Path resolution: ensure imports work from any working directory
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import utils

# ---------------------------------------------------------------------------
# File path constants
# ---------------------------------------------------------------------------
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "validation_rules.json")
SOURCE_PATH = os.path.join(PROJECT_ROOT, "data", "raw_source_mushaf.txt")
LOG_PATH = os.path.join(PROJECT_ROOT, "logs", "audit_execution.log")
REPORT_PATH = os.path.join(PROJECT_ROOT, "reports", "final_audit_summary.txt")


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

_log_handle = None


def _open_log():
    """Opens the log file for writing, creating directories if needed."""
    global _log_handle
    log_dir = os.path.dirname(LOG_PATH)
    if not os.path.isdir(log_dir):
        os.makedirs(log_dir)
    _log_handle = open(LOG_PATH, "w", encoding="utf-8")


def _close_log():
    """Flushes and closes the log file."""
    global _log_handle
    if _log_handle:
        _log_handle.flush()
        _log_handle.close()
        _log_handle = None


def log(level, message):
    """
    Writes a timestamped log entry to both stdout and the log file.

    Args:
        level (str): Log level string, e.g. 'INFO', 'WARNING', 'ERROR'.
        message (str): The log message body.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = "[{}] {}: {}".format(timestamp, level, message)
    print(entry)
    if _log_handle:
        _log_handle.write(entry + "\n")


# ---------------------------------------------------------------------------
# Configuration loader
# ---------------------------------------------------------------------------

def load_config(path):
    """
    Loads and returns the JSON configuration file as a Python dictionary.

    Args:
        path (str): Path to the JSON config file.

    Returns:
        dict: Parsed configuration object.
    """
    log("INFO", "Loading configuration from: {}".format(path))
    if not os.path.isfile(path):
        log("FATAL", "Configuration file not found: {}".format(path))
        sys.exit(1)
    try:
        with open(path, "r", encoding="utf-8") as fh:
            config = json.load(fh)
        log("INFO", "Configuration loaded successfully.")
        return config
    except ValueError as e:
        log("FATAL", "JSON parse error in config: {}".format(str(e)))
        sys.exit(1)


# ---------------------------------------------------------------------------
# Core parsing pass: build per-Surah structural data
# ---------------------------------------------------------------------------

def parse_source_file(lines, config):
    """
    Streams all source lines and builds a structured representation
    of each Surah's content for validation.

    Returns a list of Surah records, each being a dict:
    {
        "surah_num": int,
        "header_line": int,
        "has_bismillah": bool,
        "bismillah_line": int or None,
        "verses": [(verse_num: int, line_num: int), ...]
    }

    Args:
        lines (list): List of (line_number, line_content) tuples.
        config (dict): Parsed configuration dictionary.

    Returns:
        list of dict: One record per detected Surah.
    """
    log("INFO", "Beginning line-by-line parsing of source file.")

    bismillah_pattern = config.get("bismillah_pattern", "Bismillah ir-Rahman ir-Raheem")
    surahs = []
    current_surah = None

    for line_num, line in lines:
        if utils.is_comment_or_empty(line):
            continue

        if utils.is_surah_header_line(line):
            # Finalise the previous Surah record before starting a new one
            if current_surah is not None:
                surahs.append(current_surah)
                log("INFO", "Surah {} parsing complete. Verses found: {}.".format(
                    current_surah["surah_num"], len(current_surah["verses"])))

            surah_num = utils.extract_surah_number_from_header(line)
            if surah_num is None:
                log("WARNING", "Line {}: Could not parse Surah number from header: '{}'".format(
                    line_num, line.strip()))
                current_surah = None
                continue

            log("INFO", "Line {}: Detected Surah {} header.".format(line_num, surah_num))
            current_surah = {
                "surah_num": surah_num,
                "header_line": line_num,
                "has_bismillah": False,
                "bismillah_line": None,
                "verses": []
            }
            continue

        if current_surah is None:
            continue

        # Check for Bismillah line (must appear before first verse)
        if utils.has_bismillah_prefix(line, bismillah_pattern):
            if not current_surah["verses"]:
                current_surah["has_bismillah"] = True
                current_surah["bismillah_line"] = line_num
                log("INFO", "Line {}: Bismillah found for Surah {}.".format(
                    line_num, current_surah["surah_num"]))
            continue

        # Parse verse marker lines
        if utils.is_verse_marker_line(line):
            surah_num, verse_num = utils.extract_surah_and_verse(line)
            if surah_num != current_surah["surah_num"]:
                log("WARNING",
                    "Line {}: Verse marker Surah {} found inside Surah {} block.".format(
                        line_num, surah_num, current_surah["surah_num"]))
                continue
            current_surah["verses"].append((verse_num, line_num))
            log("INFO", "Line {}: Parsed verse [{}: {}].".format(
                line_num, surah_num, verse_num))

    # Append the last Surah
    if current_surah is not None:
        surahs.append(current_surah)
        log("INFO", "Surah {} parsing complete. Verses found: {}.".format(
            current_surah["surah_num"], len(current_surah["verses"])))

    log("INFO", "Parsing complete. Total Surahs detected: {}.".format(len(surahs)))
    return surahs


# ---------------------------------------------------------------------------
# Validation Rules
# ---------------------------------------------------------------------------

def rule_01_bismillah_check(surah_record, config):
    """
    Rule 01 — Bismillah Metadata Check.

    Every Surah EXCEPT those listed in 'surah_without_bismillah'
    (i.e., Surah 9: At-Tawbah) must begin with the Bismillah line.
    Surah 9 is exempt — its absence is textually correct.

    Args:
        surah_record (dict): A single parsed Surah record.
        config (dict): Configuration dictionary.

    Returns:
        dict or None: An anomaly dict if a violation is found, else None.
    """
    surah_num = surah_record["surah_num"]
    exempt_surahs = config.get("surah_without_bismillah", [9])

    if surah_num in exempt_surahs:
        log("INFO", "Rule 01: Surah {} is exempt from Bismillah requirement (At-Tawbah). PASS.".format(
            surah_num))
        return None

    if not surah_record["has_bismillah"]:
        line_ref = surah_record["header_line"]
        log("ERROR",
            "Rule 01 Violation — Surah {}: Missing Bismillah header. "
            "Expected before Line ~{}.".format(surah_num, line_ref + 1))
        return {
            "surah_num": surah_num,
            "rule": "Rule 01",
            "error_type": "Missing Bismillah",
            "detail": (
                "Surah {} is missing its Bismillah introductory line. "
                "All Surahs except At-Tawbah (9) must begin with "
                "'Bismillah ir-Rahman ir-Raheem'. "
                "Detected near source line {}.".format(surah_num, line_ref)
            ),
            "severity": "MEDIUM"
        }

    log("INFO", "Rule 01: Surah {} Bismillah check PASSED.".format(surah_num))
    return None


def rule_02_sequence_check(surah_record, config):
    """
    Rule 02 — Verse Sequence Continuity Check.

    Verifies that the verse numbers for a Surah form a gapless,
    monotonically increasing sequence starting from 1.
    Any gap, duplication, or non-unit increment is flagged.

    Args:
        surah_record (dict): A single parsed Surah record.
        config (dict): Configuration dictionary.

    Returns:
        list of dict: A list of anomaly dicts (may be empty).
    """
    surah_num = surah_record["surah_num"]
    verses = surah_record["verses"]
    anomalies = []

    if not verses:
        log("WARNING", "Rule 02: Surah {} has no parsed verses. Skipping sequence check.".format(
            surah_num))
        return anomalies

    expected_verse = 1
    for verse_num, line_num in verses:
        if verse_num == expected_verse:
            expected_verse += 1
        elif verse_num > expected_verse:
            # One or more verses are missing
            missing = list(range(expected_verse, verse_num))
            for m in missing:
                log("ERROR",
                    "Rule 02 Violation — Surah {}: Verse [{}:{}] missing. "
                    "Sequence jumped to [{}:{}] at Line {}.".format(
                        surah_num, surah_num, m,
                        surah_num, verse_num, line_num))
                anomalies.append({
                    "surah_num": surah_num,
                    "rule": "Rule 02",
                    "error_type": "Sequence Continuity Break",
                    "detail": (
                        "Surah {}: Verse [{}:{}] is absent from the sequence. "
                        "The text jumps directly from [{}:{}] to [{}:{}] at "
                        "source line {}. One complete verse is unaccounted for.".format(
                            surah_num,
                            surah_num, m,
                            surah_num, m - 1,
                            surah_num, verse_num,
                            line_num
                        )
                    ),
                    "severity": "HIGH"
                })
            expected_verse = verse_num + 1
        else:
            # verse_num < expected_verse: duplicate or regression
            log("ERROR",
                "Rule 02 Violation — Surah {}: Unexpected verse number [{}:{}] "
                "at Line {}. Expected [{}:{}].".format(
                    surah_num, surah_num, verse_num, line_num,
                    surah_num, expected_verse))
            anomalies.append({
                "surah_num": surah_num,
                "rule": "Rule 02",
                "error_type": "Sequence Regression or Duplicate",
                "detail": (
                    "Surah {}: Verse [{}:{}] appears out of order or is a "
                    "duplicate at source line {}. Expected verse number {}.".format(
                        surah_num, surah_num, verse_num, line_num, expected_verse)
                ),
                "severity": "HIGH"
            })

    if not anomalies:
        log("INFO", "Rule 02: Surah {} sequence check PASSED.".format(surah_num))

    return anomalies


def rule_03_volumetric_check(surah_record, config):
    """
    Rule 03 — Volumetric (Total Verse Count) Check.

    Compares the count of parsed verses against the known correct total
    as defined in 'known_verse_counts' in the configuration.
    Only Surahs present in the config are evaluated.

    Args:
        surah_record (dict): A single parsed Surah record.
        config (dict): Configuration dictionary.

    Returns:
        dict or None: An anomaly dict if a mismatch is found, else None.
    """
    surah_num = surah_record["surah_num"]
    known_counts = config.get("known_verse_counts", {})
    surah_key = str(surah_num)

    if surah_key not in known_counts:
        log("INFO",
            "Rule 03: Surah {} not in known_verse_counts. Skipping volumetric check.".format(
                surah_num))
        return None

    expected_count = known_counts[surah_key]
    actual_count = len(surah_record["verses"])

    if actual_count != expected_count:
        log("ERROR",
            "Rule 03 Violation — Surah {}: Expected {} verses, found {} verses.".format(
                surah_num, expected_count, actual_count))
        return {
            "surah_num": surah_num,
            "rule": "Rule 03",
            "error_type": "Volumetric Mismatch",
            "detail": (
                "Surah {}: The known correct verse count is {} but only {} "
                "verse markers were detected in the source file. "
                "Deficit: {} verse(s) unaccounted for.".format(
                    surah_num, expected_count, actual_count,
                    expected_count - actual_count)
            ),
            "severity": "CRITICAL"
        }

    log("INFO",
        "Rule 03: Surah {} volumetric check PASSED. ({}/{} verses).".format(
            surah_num, actual_count, expected_count))
    return None


# ---------------------------------------------------------------------------
# Report writer
# ---------------------------------------------------------------------------

def write_report(anomalies, surahs_scanned, run_timestamp, config):
    """
    Writes the formal human-readable audit report to the reports directory.

    Args:
        anomalies (list of dict): All detected anomaly records.
        surahs_scanned (int): Total number of Surahs processed.
        run_timestamp (str): The formatted run datetime string.
        config (dict): Configuration dictionary.
    """
    log("INFO", "Exporting final summaries to: {}".format(REPORT_PATH))

    report_dir = os.path.dirname(REPORT_PATH)
    if not os.path.isdir(report_dir):
        os.makedirs(report_dir)

    overall_status = "FAILED" if anomalies else "PASSED"
    total_anomalies = len(anomalies)

    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}

    sorted_anomalies = sorted(
        anomalies,
        key=lambda x: (x["surah_num"], severity_order.get(x["severity"], 9))
    )

    separator_heavy = "=" * 72
    separator_light = "-" * 72

    lines = []
    lines.append(separator_heavy)
    lines.append("  DIGITAL MUSHAF TEXT AUDITOR — FINAL AUDIT REPORT")
    lines.append(separator_heavy)
    lines.append("")
    lines.append("  EXECUTIVE SUMMARY")
    lines.append(separator_light)
    lines.append("  Date of Run          : {}".format(run_timestamp))
    lines.append("  Target File          : {}".format(SOURCE_PATH))
    lines.append("  Configuration File   : {}".format(CONFIG_PATH))
    lines.append("  Overall Audit Status : {}".format(overall_status))
    lines.append("")
    lines.append("  VOLUMETRIC METRICS")
    lines.append(separator_light)
    lines.append("  Total Surahs Scanned : {}".format(surahs_scanned))
    lines.append("  Total Anomalies      : {}".format(total_anomalies))
    lines.append("")

    if not anomalies:
        lines.append("  No anomalies detected. Source file passed all validation rules.")
    else:
        lines.append("  ITEMIZED ANOMALY BREAKDOWN")
        lines.append(separator_light)
        lines.append("  {:<8} {:<10} {:<28} {:<10}".format(
            "Surah", "Rule", "Error Type", "Severity"))
        lines.append("  " + separator_light)

        for a in sorted_anomalies:
            lines.append("  {:<8} {:<10} {:<28} {:<10}".format(
                a["surah_num"],
                a["rule"],
                a["error_type"],
                a["severity"]
            ))

        lines.append("")
        lines.append("  DETAILED ANOMALY DESCRIPTIONS")
        lines.append(separator_light)

        for idx, a in enumerate(sorted_anomalies, start=1):
            lines.append("")
            lines.append("  [Anomaly {}]".format(idx))
            lines.append("  Surah        : {}".format(a["surah_num"]))
            lines.append("  Rule         : {}".format(a["rule"]))
            lines.append("  Error Type   : {}".format(a["error_type"]))
            lines.append("  Severity     : {}".format(a["severity"]))
            lines.append("  Description  :")
            # Word-wrap detail text at 64 chars
            detail = a["detail"]
            words = detail.split()
            current_line = "               "
            for word in words:
                if len(current_line) + len(word) + 1 > 72:
                    lines.append(current_line)
                    current_line = "               " + word
                else:
                    if current_line.strip() == "":
                        current_line += word
                    else:
                        current_line += " " + word
            if current_line.strip():
                lines.append(current_line)

    lines.append("")
    lines.append(separator_heavy)
    lines.append("  REMEDIATION RECOMMENDATIONS")
    lines.append(separator_heavy)
    lines.append("")

    recs = []
    error_types_found = set(a["error_type"] for a in anomalies)

    if "Volumetric Mismatch" in error_types_found:
        recs.append((
            "1. Restore Missing Verse Markers (CRITICAL Priority)",
            [
                "One or more Surahs show a deficit in detected verse markers",
                "compared to their authoritative known counts. The source text",
                "must be cross-referenced against a certified Mushaf edition",
                "(e.g., the Madinah Mushaf). Each missing verse marker must be",
                "re-inserted at its correct positional index before re-auditing."
            ]
        ))

    if "Sequence Continuity Break" in error_types_found:
        recs.append((
            "2. Repair Verse Sequence Gaps (HIGH Priority)",
            [
                "The sequence validator detected one or more positional gaps",
                "in the verse numbering chain of a Surah. Every absent verse",
                "must be located in a reference source, assigned its correct",
                "marker, and re-inserted at its canonical position to restore",
                "the unbroken sequence before the next audit cycle."
            ]
        ))

    if "Missing Bismillah" in error_types_found:
        recs.append((
            "3. Restore Missing Bismillah Headers (MEDIUM Priority)",
            [
                "One or more Surahs are absent their opening Bismillah line.",
                "The Bismillah — 'Bismillah ir-Rahman ir-Raheem' — must precede",
                "the first verse of every Surah except At-Tawbah (Surah 9),",
                "which by scholarly consensus and textual tradition does not",
                "carry an opening Bismillah. All other Surahs require it."
            ]
        ))

    if not recs:
        lines.append("  No remediation required. All checks passed.")
    else:
        for title, body in recs:
            lines.append("  {}".format(title))
            for body_line in body:
                lines.append("    {}".format(body_line))
            lines.append("")

    lines.append(separator_heavy)
    lines.append("  END OF REPORT")
    lines.append(separator_heavy)

    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    log("INFO", "Final audit report written successfully.")


# ---------------------------------------------------------------------------
# Main execution entry point
# ---------------------------------------------------------------------------

def main():
    run_start = datetime.datetime.now()
    run_timestamp = run_start.strftime("%Y-%m-%d %H:%M:%S")

    _open_log()

    log("INFO", "=" * 60)
    log("INFO", "Digital Mushaf Text Auditor — Execution Start")
    log("INFO", "Run Timestamp: {}".format(run_timestamp))
    log("INFO", "=" * 60)

    # Step 1: Load config
    config = load_config(CONFIG_PATH)

    flags = config.get("validation_flags", {})
    enable_volumetric = flags.get("enable_volumetric_check", True)
    enable_sequence = flags.get("enable_sequence_check", True)
    enable_bismillah = flags.get("enable_bismillah_check", True)

    log("INFO", "Validation flags — Bismillah: {}, Sequence: {}, Volumetric: {}.".format(
        enable_bismillah, enable_sequence, enable_volumetric))

    # Step 2: Read source file
    log("INFO", "Reading source file: {}".format(SOURCE_PATH))
    lines = utils.read_file_lines(SOURCE_PATH)
    log("INFO", "Source file loaded. Total lines read: {}.".format(len(lines)))

    # Step 3: Parse source into Surah records
    surahs = parse_source_file(lines, config)

    # Step 4: Run validation rules across all Surahs
    all_anomalies = []

    log("INFO", "-" * 60)
    log("INFO", "Beginning validation rule execution.")
    log("INFO", "-" * 60)

    for surah_record in surahs:
        snum = surah_record["surah_num"]
        log("INFO", "--- Validating Surah {} ---".format(snum))

        if enable_bismillah:
            anomaly = rule_01_bismillah_check(surah_record, config)
            if anomaly:
                all_anomalies.append(anomaly)

        if enable_sequence:
            seq_anomalies = rule_02_sequence_check(surah_record, config)
            all_anomalies.extend(seq_anomalies)

        if enable_volumetric:
            anomaly = rule_03_volumetric_check(surah_record, config)
            if anomaly:
                all_anomalies.append(anomaly)

    log("INFO", "-" * 60)
    log("INFO", "Validation complete. Total anomalies detected: {}.".format(
        len(all_anomalies)))
    log("INFO", "-" * 60)

    # Step 5: Write report
    write_report(all_anomalies, len(surahs), run_timestamp, config)

    run_end = datetime.datetime.now()
    duration = (run_end - run_start).total_seconds()
    log("INFO", "Audit run completed in {:.2f} seconds.".format(duration))
    log("INFO", "Log written to: {}".format(LOG_PATH))
    log("INFO", "Report written to: {}".format(REPORT_PATH))
    log("INFO", "Digital Mushaf Text Auditor — Execution End.")

    _close_log()


if __name__ == "__main__":
    main()

    