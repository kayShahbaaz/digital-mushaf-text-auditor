# Digital Mushaf Text Auditor

A lightweight Python 3 utility for validating the structural integrity
of ASCII-encoded Quranic text datasets using standardized verse markers.

No third-party dependencies are required.

---

## Project Overview

The Digital Mushaf Text Auditor performs automated validation checks
against Mushaf text files formatted with verse markers such as:

```text
[1:1]
[9:5]
[114:6]
```

The validator currently performs three core integrity checks:

| Rule     | Validation Type         | Description |
|----------|-------------------------|-------------|
| Rule 01  | Bismillah Metadata      | Checks whether a Surah contains the expected Bismillah line |
| Rule 02  | Sequence Continuity     | Detects missing or skipped verse markers |
| Rule 03  | Volumetric Validation   | Compares detected verse totals against expected counts |

Surah 9 (At-Tawbah) is excluded from the Bismillah validation rule.

---

## Repository Structure

```text
digital-mushaf-text-auditor/
│
├── config/
│   ├── surah_metadata.json
│   └── validation_rules.json
│
├── data/
│   └── raw_source_mushaf.txt
│
├── src/
│   ├── utils.py
│   └── integrity_checker.py
│
├── logs/
│   └── audit_execution.log
│
├── reports/
│   └── final_audit_summary.txt
│
└── README.md
```

---

## Requirements

- Python 3.6+
- Standard library modules only
- No external packages required

Modules used:

- os
- sys
- json
- datetime

---

## Running the Auditor

Run from the project root directory:

```bash
python3 src/integrity_checker.py
```

After execution, the following output files are generated automatically:

```text
logs/audit_execution.log
reports/final_audit_summary.txt
```

---

## Source File Format

The source dataset must follow a simple structured format:

```text
--- Surah 1: Al-Fatiha ---
Bismillah ir-Rahman ir-Raheem
[1:1] Verse text
[1:2] Verse text
```

Notes:

- Lines beginning with `#` are ignored
- Blank lines are skipped
- Verse markers must follow `[Surah:Verse]`
- Surah 9 should not contain a Bismillah line

---

## Sample Validation Failures

The included sample dataset contains intentional structural issues
for testing the validation rules.

| Surah | Issue | Expected Result |
|-------|-------|----------------|
| 1 | Missing `[1:7]` marker | Rule 03 failure |
| 9 | Missing `[9:4]` marker | Rule 02 failure |
| 114 | Missing Bismillah line | Rule 01 failure |

---

## Validation Pipeline

```text
Load configuration
        ↓
Read source dataset
        ↓
Parse Surah structure
        ↓
Run validation rules
        ↓
Collect anomalies
        ↓
Write logs and reports
```

---

## Output Files

### `logs/audit_execution.log`

Contains timestamped execution events including parsing operations,
rule checks, warnings, and detected violations.

### `reports/final_audit_summary.txt`

Contains a structured audit summary including:

- overall audit status
- anomaly totals
- validation failures
- remediation recommendations

---

## Notes

This repository was designed as a lightweight validation prototype
using only standard Python modules and plain-text source datasets.

---

**@kayShahbaaz (kayn0x)**