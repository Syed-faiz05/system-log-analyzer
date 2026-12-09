"""Core log analysis and error detection module."""

from pathlib import Path
from typing import TypedDict

VALID_LEVELS = ("INFO", "WARNING", "ERROR")


class AnalysisResult(TypedDict):
    """Structured result returned by analyze_and_report()."""

    total_entries: int
    counts: dict[str, int]
    repeated_errors: dict[str, int]
    most_frequent_errors: dict[str, int]
    report_written: bool


def _validate_file_path(file_path: str | Path, file_label: str) -> Path | None:
    """Validate that a file path is a non-empty string/Path and not a directory."""
    if not isinstance(file_path, (str, Path)):
        print(f"Error: {file_label} path must be a string or Path.")
        return None

    if isinstance(file_path, str):
        stripped_path = file_path.strip()
        if not stripped_path:
            print(f"Error: {file_label} path cannot be empty.")
            return None
        path = Path(stripped_path)
    else:
        path = file_path

    if path.is_dir():
        print(f"Error: '{path}' is a directory, not a file.")
        return None

    return path


def validate_log_file_path(file_path: str | Path) -> Path | None:
    """Validate the input log file path before processing.

    Args:
        file_path: Path to the log file.

    Returns:
        A validated Path object, or None if the path is invalid.
    """
    return _validate_file_path(file_path, "Log file")


def _parse_log_entry(entry: str) -> tuple[str, str] | None:
    """Extract normalized (LEVEL, message) from a log line, or None if invalid."""
    if not isinstance(entry, str) or ":" not in entry:
        return None

    level_part, message_part = entry.split(":", 1)
    level = level_part.strip().upper()
    message = message_part.strip()
    if not level or not message:
        return None

    return level, message


def _read_log_file_with_status(file_path: str | Path) -> tuple[list[str], bool]:
    """Read and clean log entries, returning (entries, read_succeeded)."""
    validated_path = validate_log_file_path(file_path)
    if validated_path is None:
        return [], False

    entries: list[str] = []

    try:
        with open(validated_path, "r", encoding="utf-8") as file:
            for line in file:
                cleaned_line = line.strip()
                if cleaned_line:
                    entries.append(cleaned_line)
    except FileNotFoundError:
        print(f"Error: Log file not found at '{validated_path}'.")
        return [], False
    except PermissionError:
        print(f"Error: Permission denied when reading '{validated_path}'.")
        return [], False
    except UnicodeDecodeError:
        print(
            f"Error: Could not decode '{validated_path}' as UTF-8 text. "
            "Please provide a valid text log file."
        )
        return [], False
    except OSError as exc:
        print(f"Error: Could not read log file '{validated_path}': {exc}")
        return [], False

    return entries, True


def read_log_file(file_path: str | Path) -> list[str]:
    """Read a log file line by line and return non-empty, stripped entries.

    Args:
        file_path: Path to the log file to read.

    Returns:
        A list of cleaned log entry strings. Returns an empty list if the
        file is empty, missing, invalid, or cannot be read.
    """
    entries, _ = _read_log_file_with_status(file_path)
    return entries


def classify_logs(log_entries: list[str]) -> dict[str, int]:
    """Count INFO, WARNING, ERROR, and UNKNOWN entries from parsed log lines.

    Args:
        log_entries: List of cleaned log entry strings from read_log_file().

    Returns:
        A dictionary mapping log levels ('INFO', 'WARNING', 'ERROR',
        'UNKNOWN') to their occurrence counts.
    """
    counts = {
        "INFO": 0,
        "WARNING": 0,
        "ERROR": 0,
        "UNKNOWN": 0,
    }

    if not log_entries or isinstance(log_entries, (str, bytes)):
        return counts

    for entry in log_entries:
        parsed = _parse_log_entry(entry)
        if parsed is not None and parsed[0] in VALID_LEVELS:
            counts[parsed[0]] += 1
        else:
            counts["UNKNOWN"] += 1

    return counts


def find_repeated_errors(log_entries: list[str]) -> dict[str, int]:
    """Identify distinct ERROR entries that appear more than once.

    Results are sorted from highest to lowest occurrence count.

    Args:
        log_entries: List of cleaned log entry strings from read_log_file().

    Returns:
        A dictionary mapping repeated ERROR entries to their occurrence counts.
    """
    if not log_entries or isinstance(log_entries, (str, bytes)):
        return {}

    error_counts: dict[str, int] = {}

    for entry in log_entries:
        parsed = _parse_log_entry(entry)
        if parsed is None or parsed[0] != "ERROR":
            continue

        normalized_error = f"ERROR: {parsed[1]}"
        error_counts[normalized_error] = error_counts.get(normalized_error, 0) + 1

    repeated = [
        (error, count)
        for error, count in error_counts.items()
        if count > 1
    ]
    repeated.sort(key=lambda item: item[1], reverse=True)
    return dict(repeated)


def get_most_frequent_errors(repeated_errors: dict[str, int]) -> dict[str, int]:
    """Return the most frequently occurring repeated error(s), including ties.

    Args:
        repeated_errors: Dictionary returned by find_repeated_errors().

    Returns:
        A dictionary containing only the error(s) with the highest count,
        or an empty dictionary if there are no repeated errors.
    """
    if not repeated_errors:
        return {}

    highest_count = max(repeated_errors.values())
    return {
        error: count
        for error, count in repeated_errors.items()
        if count == highest_count
    }


def _build_report_text(
    total_entries: int,
    counts: dict[str, int],
    repeated_errors: dict[str, int],
    most_frequent_errors: dict[str, int],
) -> str:
    """Format the log analysis summary and repeated errors as readable text."""
    lines = [
        "SYSTEM LOG ANALYSIS & ERROR REPORT",
        "==================================",
        f"Total Log Entries: {total_entries}",
        "",
        "Log Level Counts",
        "----------------",
        f"INFO: {counts['INFO']}",
        f"WARNING: {counts['WARNING']}",
        f"ERROR: {counts['ERROR']}",
    ]

    if counts.get("UNKNOWN", 0) > 0:
        lines.append(f"UNKNOWN: {counts['UNKNOWN']}")

    lines.extend([
        "",
        "Repeated Errors",
        "---------------",
    ])

    if repeated_errors:
        for error, count in repeated_errors.items():
            lines.append(f"{error} -> {count}")

        lines.extend([
            "",
            "Most Frequent Error(s)",
            "----------------------",
        ])
        for error, count in most_frequent_errors.items():
            lines.append(f"{error} -> {count}")
    else:
        lines.append("No repeated errors found.")

    return "\n".join(lines) + "\n"


def _write_report_file(report_file_path: str | Path, report_text: str) -> bool:
    """Write formatted report text to disk, handling write errors safely."""
    validated_report_path = _validate_file_path(report_file_path, "Report file")
    if validated_report_path is None:
        return False

    try:
        with open(validated_report_path, "w", encoding="utf-8") as report_file:
            report_file.write(report_text)
    except PermissionError:
        print(
            "Error: Permission denied when writing report to "
            f"'{validated_report_path}'."
        )
        return False
    except OSError as exc:
        print(f"Error: Could not write report to '{validated_report_path}': {exc}")
        return False

    print(f"Report generated successfully: '{validated_report_path}'.")
    return True


def analyze_and_report(
    log_file_path: str | Path = "sample.log",
    report_file_path: str | Path = "error_report.txt",
) -> AnalysisResult | None:
    """Read, classify, detect repeated errors, and write the report in one pass.

    Args:
        log_file_path: Path to the input log file.
        report_file_path: Path where the generated report should be saved.

    Returns:
        An AnalysisResult dictionary, or None if reading the log file failed.
    """
    log_entries, read_ok = _read_log_file_with_status(log_file_path)
    if not read_ok:
        return None

    counts = classify_logs(log_entries)
    repeated_errors = find_repeated_errors(log_entries)
    most_frequent_errors = get_most_frequent_errors(repeated_errors)
    report_text = _build_report_text(
        len(log_entries),
        counts,
        repeated_errors,
        most_frequent_errors,
    )
    report_written = _write_report_file(report_file_path, report_text)

    return {
        "total_entries": len(log_entries),
        "counts": counts,
        "repeated_errors": repeated_errors,
        "most_frequent_errors": most_frequent_errors,
        "report_written": report_written,
    }


def generate_report(
    log_file_path: str | Path = "sample.log",
    report_file_path: str | Path = "error_report.txt",
) -> bool:
    """Analyze a log file and write a summary report to error_report.txt.

    Args:
        log_file_path: Path to the input log file.
        report_file_path: Path where the generated report should be saved.

    Returns:
        True if the report was generated successfully, False otherwise.
    """
    result = analyze_and_report(log_file_path, report_file_path)
    if result is None:
        return False

    return result["report_written"]
