# PR Description: Monthly Complaint Ingestion into DuckDB (`loader-jaswanth` → `main`)

## Title

`feat(ingestion): load monthly complaint CSV into DuckDB with run-log accounting`

## Summary

Implements end-to-end single-command ingestion of a monthly KJSL complaint CSV file into DuckDB (`raw_complaints`, `rejected_complaints`, and `ingestion_run_log`) while enforcing strict row accounting (`rows_read == rows_loaded + rows_set_aside`), preserving raw source values, preventing duplicate file loads, and updating project documentation and container packaging.

## Changes Made & Why

### 1. Monthly DuckDB Ingestion (`pipeline/ingest.py`, `pipeline/__init__.py`)

- **What:** Added `ingest_monthly_file(file_path, db_path, force)` along with `ensure_tables()`, `compute_file_sha256()`, `format_run_summary()`, and a `python -m pipeline.ingest` CLI.
- **Why:**
  - **Preserve original source data:** CSVs are read with `dtype=str` and stored as `VARCHAR` in `raw_complaints` and `rejected_complaints` (plus `source_file`, `source_row_num`, `loaded_at`) so mixed date formats, phone/ID formatting, and missing fields are retained without silent coercion.
  - **Row-level accountability & validation contract:** Integrates with `pipeline.validate.validate_complaints` when present and includes a matching `_fallback_validate_complaints` implementation so `pipeline/validate.py` remains untouched to avoid merge conflicts with `feature/data-validation`. Valid rows load into `raw_complaints`, invalid rows are set aside into `rejected_complaints` with JSON `reason_codes`, and `rows_read == rows_loaded + rows_set_aside` is verified before committing inside a single DuckDB transaction.
  - **Idempotency across repeated loads:** Tracks `file_name` and SHA-256 `file_hash` in `ingestion_run_log` so re-running the same file records `SKIPPED_DUPLICATE` (`0/0/0`) instead of duplicating rows (supports `--force` to replace a previously loaded `source_file` atomically). Because `COMP_NO` repeats within the November 2025 export itself, file-level deduplication preserves all source rows pending business-rule clarification.
  - **PII protection:** `CONSUMER`, `MOBILE`, and `LOCALITY` are never logged to stdout or stored in `ingestion_run_log`.

### 2. CLI Entry Point (`pipeline.py`)

- **What:** Wired `--file`, `--db`, and `--force` flags to `pipeline.ingest`. Running `python pipeline.py` without `--file` still exits `0` with usage guidance.
- **Why:** Enables loading a monthly file with a single command (`python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv`) without breaking argument-free execution (such as the default `Dockerfile` `CMD`).

### 3. Automated Tests (`tests/test_ingest.py`)

- **What:** Added 6 pytest unit/integration tests using synthetic, PII-free fixtures covering valid/rejected partitioning, `ingestion_run_log` accounting, duplicate-load skipping and `--force` replacement, raw string preservation, missing-column errors, CLI execution, and PII-free summary formatting.
- **Why:** Verifies row accounting, idempotency, and DuckDB persistence automatically in CI without relying on gitignored client files.

### 4. Project Structure, Operational Guide & Docker (`README.md`, `Dockerfile`)

- **What:**
  - Updated `README.md` (Repository Structure, Running the Pipeline, Verification Results, and Development Status) to document `pipeline/`, `tests/test_ingest.py`, local gitignored `data/raw/` and `data/processed/civicpulse.duckdb` layout, and step-by-step usage/verification commands.
  - Updated `Dockerfile` to `COPY pipeline/ ./pipeline/` alongside `pipeline.py`.
- **Why:** Replaces the outdated stub documentation with clear onboarding/run instructions while keeping client data protection rules in `.gitignore` (`/data/raw/`, `/data/processed/`, `*.duckdb`) intact, and ensures containerized runs include the `pipeline` package.

## Verification

- **Automated tests (`python -m pytest -v`):** `8 passed` (`6` in `tests/test_ingest.py`, `2` in `tests/test_validation.py`).
- **Dependency check (`python -m pip check`):** `No broken requirements found.`
- **End-to-end monthly load (`python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv`):**
  - `Status`: `LOADED`
  - `Rows read`: `2101`
  - `Rows loaded`: `2068` (`raw_complaints`)
  - `Rows set aside`: `33` (`rejected_complaints`, `CLOSE_BEFORE_REG`: `33`)
  - `Accounting reconciled`: `True` (`2101 == 2068 + 33`)
  - `Execution time`: `0.4802s`
- **Argument-free CLI (`python pipeline.py`):** Exited `0` cleanly.

## Notes for Reviewers

- Once `feature/data-validation` is merged into `main`, `_fallback_validate_complaints` in `pipeline/ingest.py` can be removed to use `pipeline.validate.validate_complaints` directly.
- No raw client CSVs or `.duckdb` files are included in this PR (protected by `.gitignore`).
