"""Automated unit tests for the System Log Analyzer module and CLI."""

import pytest

from log_analyzer import (
    analyze_and_report,
    classify_logs,
    find_repeated_errors,
    generate_report,
    get_most_frequent_errors,
    read_log_file,
    validate_log_file_path,
)
from main import main


@pytest.fixture
def valid_log_file(tmp_path):
    """Create a temporary log file independent of the project's sample.log."""
    log_file = tmp_path / "test_app.log"
    log_file.write_text(
        "\n".join([
            "INFO: Application started",
            "INFO: User logged in",
            "WARNING: High memory usage",
            "ERROR: Database connection failed",
            "INFO: Request completed",
            "ERROR: Payment processing failed",
            "WARNING: Disk space running low",
            "ERROR: Database connection failed",
        ])
        + "\n",
        encoding="utf-8",
    )
    return log_file


# --- validate_log_file_path() tests ---


def test_validate_log_file_path_accepts_valid_path(valid_log_file):
    """validate_log_file_path should return a Path object for a valid file path."""
    validated = validate_log_file_path(str(valid_log_file))

    assert validated == valid_log_file


def test_validate_log_file_path_rejects_empty_and_invalid_paths(tmp_path, capsys):
    """validate_log_file_path should reject empty strings, directories, and bad types."""
    assert validate_log_file_path("") is None
    assert validate_log_file_path("   ") is None
    assert validate_log_file_path(tmp_path) is None
    assert validate_log_file_path(123) is None  # type: ignore[arg-type]

    output = capsys.readouterr().out
    assert "cannot be empty" in output
    assert "is a directory" in output


# --- read_log_file() tests ---


def test_read_log_file_returns_cleaned_entries(valid_log_file):
    """read_log_file should return all non-empty log lines from a valid file."""
    entries = read_log_file(valid_log_file)

    assert len(entries) == 8
    assert entries[0] == "INFO: Application started"
    assert entries[-1] == "ERROR: Database connection failed"


def test_read_log_file_ignores_blank_and_whitespace_lines(tmp_path):
    """read_log_file should strip surrounding whitespace and ignore blank lines."""
    log_file = tmp_path / "whitespace.log"
    log_file.write_text(
        "  INFO: Started  \n\n   \n\tERROR: Timeout\r\n  \n",
        encoding="utf-8",
    )

    entries = read_log_file(log_file)

    assert entries == ["INFO: Started", "ERROR: Timeout"]


def test_read_log_file_empty_file_returns_empty_list(tmp_path):
    """read_log_file should return an empty list for an empty log file."""
    empty_log = tmp_path / "empty.log"
    empty_log.write_text("", encoding="utf-8")

    entries = read_log_file(empty_log)

    assert entries == []


def test_read_log_file_missing_file_returns_empty_list(tmp_path, capsys):
    """read_log_file should handle FileNotFoundError safely and return []."""
    missing_file = tmp_path / "missing.log"

    entries = read_log_file(missing_file)

    assert entries == []
    assert "Log file not found" in capsys.readouterr().out


def test_read_log_file_permission_error_returns_empty_list(
    tmp_path, monkeypatch, capsys
):
    """read_log_file should handle PermissionError without crashing."""
    locked_file = tmp_path / "locked.log"
    locked_file.write_text("ERROR: Restricted\n", encoding="utf-8")

    def raise_permission_error(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr("builtins.open", raise_permission_error)

    entries = read_log_file(locked_file)

    assert entries == []
    assert "Permission denied" in capsys.readouterr().out


def test_read_log_file_invalid_utf8_returns_empty_list(tmp_path, capsys):
    """read_log_file should handle non-UTF-8 files safely without crashing."""
    binary_file = tmp_path / "binary.log"
    binary_file.write_bytes(b"\xff\xfe\x00\x81")

    entries = read_log_file(binary_file)

    assert entries == []
    assert "Could not decode" in capsys.readouterr().out


# --- classify_logs() tests ---


def test_classify_logs_counts_info_warning_and_error(valid_log_file):
    """classify_logs should count INFO, WARNING, and ERROR entries accurately."""
    entries = read_log_file(valid_log_file)

    counts = classify_logs(entries)

    assert counts == {
        "INFO": 3,
        "WARNING": 2,
        "ERROR": 3,
        "UNKNOWN": 0,
    }


def test_classify_logs_handles_invalid_and_unrecognized_entries():
    """classify_logs should safely classify malformed/unrecognized lines as UNKNOWN."""
    entries = [
        "INFO: Service ready",
        "DEBUG: Cache lookup",
        "Malformed entry without colon",
        "ERROR:   ",
        "INFO: User mentioned ERROR in message",
        "warning: Low disk space",
    ]

    counts = classify_logs(entries)

    assert counts == {
        "INFO": 2,
        "WARNING": 1,
        "ERROR": 0,
        "UNKNOWN": 3,
    }


def test_classify_logs_empty_and_invalid_container_returns_zero_counts():
    """classify_logs should return zero counts for empty or non-list inputs."""
    expected = {"INFO": 0, "WARNING": 0, "ERROR": 0, "UNKNOWN": 0}
    assert classify_logs([]) == expected
    assert classify_logs("ERROR: single string") == expected  # type: ignore[arg-type]


# --- find_repeated_errors() & get_most_frequent_errors() tests ---


def test_find_repeated_errors_returns_only_errors_occurring_more_than_once(
    valid_log_file,
):
    """find_repeated_errors should return repeated errors and exclude single ones."""
    entries = read_log_file(valid_log_file)

    repeated = find_repeated_errors(entries)

    assert repeated == {"ERROR: Database connection failed": 2}
    assert "ERROR: Payment processing failed" not in repeated


def test_find_repeated_errors_sorts_descending_and_normalizes_prefix():
    """find_repeated_errors should normalize ERROR prefix and sort by frequency."""
    entries = [
        "ERROR: Timeout",
        "error: Timeout",
        "ERROR: Disk full",
        "ERROR: Disk full",
        "ERROR: Disk full",
    ]

    repeated = find_repeated_errors(entries)

    assert list(repeated.items()) == [
        ("ERROR: Disk full", 3),
        ("ERROR: Timeout", 2),
    ]


def test_find_repeated_errors_excludes_non_error_and_invalid_entries():
    """find_repeated_errors should ignore repeated INFO/WARNING and invalid entries."""
    entries = [
        "",
        "INFO: User logged in",
        "INFO: User logged in",
        "INFO: ERROR mentioned inside info log",
        "INFO: ERROR mentioned inside info log",
        "WARNING: Disk space low",
        "WARNING: Disk space low",
        "ERROR: Timeout connecting to cache",
        "ERROR: Timeout connecting to cache",
        "ERROR: Timeout connecting to cache",
        "ERROR: Single failure",
        "ERROR:   ",
        "Corrupted line",
        "Corrupted line",
    ]

    repeated = find_repeated_errors(entries)

    assert repeated == {"ERROR: Timeout connecting to cache": 3}
    assert "ERROR: Single failure" not in repeated


def test_find_repeated_errors_empty_and_string_input_returns_empty_dict():
    """find_repeated_errors should return {} for empty or invalid string inputs."""
    assert find_repeated_errors([]) == {}
    assert find_repeated_errors("ERROR: Oops") == {}  # type: ignore[arg-type]


def test_get_most_frequent_errors_handles_ties_and_empty():
    """get_most_frequent_errors should return all errors tied for highest count."""
    assert get_most_frequent_errors({}) == {}
    assert get_most_frequent_errors({
        "ERROR: A": 3,
        "ERROR: B": 3,
        "ERROR: C": 2,
    }) == {
        "ERROR: A": 3,
        "ERROR: B": 3,
    }


# --- generate_report() & analyze_and_report() tests ---


def test_generate_report_writes_expected_sections(valid_log_file, tmp_path):
    """generate_report should write summary counts and repeated errors into tmp_path."""
    report_path = tmp_path / "error_report.txt"

    success = generate_report(valid_log_file, report_path)

    assert success is True
    assert report_path.exists()

    content = report_path.read_text(encoding="utf-8")
    assert "SYSTEM LOG ANALYSIS & ERROR REPORT" in content
    assert "Total Log Entries: 8" in content
    assert "INFO: 3" in content
    assert "WARNING: 2" in content
    assert "ERROR: 3" in content
    assert "ERROR: Database connection failed -> 2" in content
    assert "Most Frequent Error(s)" in content
    assert "ERROR: Payment processing failed" not in content


def test_generate_report_empty_log_file(tmp_path):
    """generate_report should safely create a zero-entry report for an empty file."""
    empty_log = tmp_path / "empty.log"
    empty_log.write_text("\n   \n", encoding="utf-8")
    report_path = tmp_path / "error_report.txt"

    success = generate_report(empty_log, report_path)

    assert success is True
    content = report_path.read_text(encoding="utf-8")
    assert "Total Log Entries: 0" in content
    assert "INFO: 0" in content
    assert "WARNING: 0" in content
    assert "ERROR: 0" in content
    assert "No repeated errors found." in content


def test_generate_report_with_invalid_entries(tmp_path):
    """generate_report should record UNKNOWN counts for invalid log entries."""
    invalid_log = tmp_path / "invalid.log"
    invalid_log.write_text(
        "INFO: Started\nNot a valid entry\nDEBUG: Trace\n",
        encoding="utf-8",
    )
    report_path = tmp_path / "error_report.txt"

    success = generate_report(invalid_log, report_path)

    assert success is True
    content = report_path.read_text(encoding="utf-8")
    assert "Total Log Entries: 3" in content
    assert "INFO: 1" in content
    assert "UNKNOWN: 2" in content


def test_generate_report_missing_log_file_returns_false(tmp_path):
    """generate_report should return False and not create a report for missing logs."""
    missing_log = tmp_path / "missing.log"
    report_path = tmp_path / "error_report.txt"

    success = generate_report(missing_log, report_path)

    assert success is False
    assert not report_path.exists()


def test_generate_report_permission_error_on_read_returns_false(
    tmp_path, monkeypatch
):
    """generate_report should return False when reading raises PermissionError."""
    locked_log = tmp_path / "locked.log"
    locked_log.write_text("ERROR: Failure\n", encoding="utf-8")
    report_path = tmp_path / "error_report.txt"

    def raise_permission_error(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr("builtins.open", raise_permission_error)

    success = generate_report(locked_log, report_path)

    assert success is False
    assert not report_path.exists()


def test_generate_report_write_error_returns_false(valid_log_file, tmp_path):
    """generate_report should return False when the report output path is unwritable."""
    bad_report_path = tmp_path / "nonexistent_dir" / "error_report.txt"

    success = generate_report(valid_log_file, bad_report_path)

    assert success is False


def test_analyze_and_report_returns_structured_summary(valid_log_file, tmp_path):
    """analyze_and_report should return structured metrics and write the report."""
    report_path = tmp_path / "error_report.txt"

    result = analyze_and_report(valid_log_file, report_path)

    assert result == {
        "total_entries": 8,
        "counts": {"INFO": 3, "WARNING": 2, "ERROR": 3, "UNKNOWN": 0},
        "repeated_errors": {"ERROR: Database connection failed": 2},
        "most_frequent_errors": {"ERROR: Database connection failed": 2},
        "report_written": True,
    }


# --- CLI main() tests ---


def test_cli_main_valid_and_missing_files(valid_log_file, tmp_path, capsys):
    """main() should return 0 for valid logs and 1 for missing logs without crashing."""
    report_path = tmp_path / "cli_report.txt"

    exit_code_ok = main([str(valid_log_file), "-o", str(report_path)])
    ok_output = capsys.readouterr().out

    assert exit_code_ok == 0
    assert report_path.exists()
    assert "Total Log Entries: 8" in ok_output
    assert "Most Frequent Error(s)" in ok_output

    missing_log = tmp_path / "missing.log"
    exit_code_missing = main([str(missing_log), "-o", str(report_path)])
    missing_output = capsys.readouterr().out

    assert exit_code_missing == 1
    assert "Log file not found" in missing_output
