"""CLI entry point for the System Log Analyzer & Error Detection Tool."""

import argparse
import sys
from collections.abc import Sequence

from log_analyzer import analyze_and_report


def parse_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse optional log input and report output file paths."""
    parser = argparse.ArgumentParser(
        description="Analyze a system log file and generate an error report."
    )
    parser.add_argument(
        "log_file",
        nargs="?",
        default="sample.log",
        help="Path to the log file to analyze (default: sample.log).",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="error_report.txt",
        help="Path for the generated report file (default: error_report.txt).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the complete log analysis and generate the error report."""
    args = parse_arguments(argv)
    result = analyze_and_report(args.log_file, args.output)
    if result is None:
        return 1

    total_entries = result["total_entries"]
    counts = result["counts"]
    repeated_errors = result["repeated_errors"]
    most_frequent_errors = result["most_frequent_errors"]

    if total_entries == 0:
        print(f"Note: Log file '{args.log_file}' is empty (0 valid entries).")

    print("\nLog Summary")
    print("-----------")
    print(f"Total Log Entries: {total_entries}")
    print(f"INFO: {counts['INFO']}")
    print(f"WARNING: {counts['WARNING']}")
    print(f"ERROR: {counts['ERROR']}")
    if counts["UNKNOWN"] > 0:
        print(f"UNKNOWN: {counts['UNKNOWN']}")

    print("\nRepeated Errors")
    print("---------------")
    if repeated_errors:
        for error, count in repeated_errors.items():
            print(f"{error} -> {count}")

        print("\nMost Frequent Error(s)")
        print("----------------------")
        for error, count in most_frequent_errors.items():
            print(f"{error} -> {count}")
    else:
        print("No repeated errors found.")

    return 0 if result["report_written"] else 1


if __name__ == "__main__":
    sys.exit(main())
