# Digital Mushaf Text Auditor — Helper Utility Functions


import os
import sys


def read_file_lines(filepath):
    """
    Reads a text file from the given filepath and returns a list of
    (line_number, line_content) tuples. Line numbers are 1-indexed.
    Strips trailing newlines but preserves leading whitespace.

    Args:
        filepath (str): Absolute or relative path to the target file.

    Returns:
        list of tuple: [(int, str), ...] where int is line number.

    Raises:
        SystemExit: If the file cannot be found or read.
    """
    if not os.path.isfile(filepath):
        print("[FATAL] File not found: {}".format(filepath))
        sys.exit(1)

    lines = []
    try:
        with open(filepath, "r", encoding="utf-8") as fh:
            for index, line in enumerate(fh, start=1):
                lines.append((index, line.rstrip("\n")))
    except IOError as e:
        print("[FATAL] Could not read file {}: {}".format(filepath, str(e)))
        sys.exit(1)

    return lines


def is_verse_marker_line(line):
    """
    Determines whether a given line contains a verse marker in the
    standardized format [Surah:Verse], e.g. [1:1], [9:5], [114:6].

    The marker must appear at the very beginning of the stripped line.

    Args:
        line (str): A single line of text from the Mushaf source file.

    Returns:
        bool: True if the line starts with a valid verse marker, else False.
    """
    stripped = line.strip()
    if not stripped.startswith("["):
        return False
    close_bracket = stripped.find("]")
    if close_bracket == -1:
        return False
    interior = stripped[1:close_bracket]
    if ":" not in interior:
        return False
    parts = interior.split(":")
    if len(parts) != 2:
        return False
    try:
        int(parts[0])
        int(parts[1])
        return True
    except ValueError:
        return False


def extract_surah_and_verse(line):
    """
    Extracts the Surah number and Verse number from a line containing
    a verse marker in the format [Surah:Verse].

    Assumes is_verse_marker_line() has already confirmed the line is valid.

    Args:
        line (str): A line confirmed to contain a verse marker.

    Returns:
        tuple: (surah_number: int, verse_number: int)

    Raises:
        ValueError: If extraction fails unexpectedly.
    """
    stripped = line.strip()
    close_bracket = stripped.find("]")
    interior = stripped[1:close_bracket]
    parts = interior.split(":")
    surah_num = int(parts[0])
    verse_num = int(parts[1])
    return surah_num, verse_num


def is_surah_header_line(line):
    """
    Determines whether a line is a Surah section header line.
    Headers follow the pattern: '--- Surah N: Name ---'

    Args:
        line (str): A single line from the source file.

    Returns:
        bool: True if the line is a Surah header, else False.
    """
    stripped = line.strip()
    return stripped.startswith("--- Surah") and stripped.endswith("---")


def extract_surah_number_from_header(line):
    """
    Extracts the Surah number from a header line formatted as:
    '--- Surah N: Name ---'

    Args:
        line (str): A Surah header line.

    Returns:
        int or None: The Surah number, or None if extraction fails.
    """
    stripped = line.strip()
    # Remove leading dashes and spaces
    content = stripped.lstrip("- ").rstrip("- ").strip()
    # content is now: 'Surah N: Name'
    if not content.lower().startswith("surah"):
        return None
    after_surah = content[len("Surah"):].strip()
    colon_idx = after_surah.find(":")
    if colon_idx == -1:
        return None
    number_str = after_surah[:colon_idx].strip()
    try:
        return int(number_str)
    except ValueError:
        return None


def has_bismillah_prefix(line, pattern):
    """
    Checks whether a given line begins with (or equals) the Bismillah pattern.
    The comparison is case-sensitive and whitespace-stripped.

    Args:
        line (str): A single line of text.
        pattern (str): The expected Bismillah string from config.

    Returns:
        bool: True if the line starts with the Bismillah pattern.
    """
    return line.strip().startswith(pattern)


def is_comment_or_empty(line):
    """
    Returns True if a line is a comment (starts with '#') or is blank,
    and should be skipped during structural parsing.

    Args:
        line (str): A single line of text.

    Returns:
        bool: True if the line should be skipped.
    """
    stripped = line.strip()
    return stripped == "" or stripped.startswith("#")
