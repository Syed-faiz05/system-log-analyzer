# System Log Analyzer & Error Detection Tool

A beginner-friendly, modular Python CLI tool that analyzes system log files, classifies log levels (`INFO`, `WARNING`, `ERROR`), detects repeated errors, highlights the most frequent errors, and generates a readable `error_report.txt`.

## Features

- Reads and cleans log files line by line (strips whitespace and skips blank lines).
- Classifies and counts `INFO`, `WARNING`, `ERROR`, and unrecognized (`UNKNOWN`) entries.
- Detects repeated `ERROR` messages (occurring more than once) sorted by frequency.
- Identifies the most frequently occurring error(s).
- Generates a formatted `error_report.txt` summary.
- Safely handles missing files, empty files, invalid paths, malformed log entries, non-UTF-8 files, and permission/write errors.
- Includes automated unit tests built with `pytest` using isolated temporary files (`tmp_path`).

## Project Structure

```text
system-log-analyzer/
├── .gitignore
├── main.py
├── log_analyzer.py
├── sample.log
├── error_report.txt
├── pytest.ini
├── requirements.txt
├── README.md
└── tests/
    └── test_log_analyzer.py
```

## Setup

```bash
cd system-log-analyzer
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install -r requirements.txt
```

## Usage

Run the analyzer with the default `sample.log` and `error_report.txt`:

```bash
python main.py
```

Or specify a custom input log file and output report path:

```bash
python main.py path/to/your.log -o custom_report.txt
```

### Example `error_report.txt` Output

```text
SYSTEM LOG ANALYSIS & ERROR REPORT
==================================
Total Log Entries: 8

Log Level Counts
----------------
INFO: 3
WARNING: 2
ERROR: 3

Repeated Errors
---------------
ERROR: Database connection failed -> 2

Most Frequent Error(s)
----------------------
ERROR: Database connection failed -> 2
```

## Running Tests

```bash
python -m pytest -v
```
