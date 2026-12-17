# CivicPulse Phase 1

**Data Foundation and Service Analytics Platform**

**Project:** CivicPulse  
**Release:** Phase 1 — v1.0.0  
**Organisation:** LogicVeda Technologies  
**Project Period:** December 2026

---

## 1. Project Overview

CivicPulse Phase 1 focuses on establishing a reliable data foundation and service analytics platform for a service operations use case.

The project aims to organise monthly complaint register exports, establish consistent data quality checks, define analytical data structures, calculate service performance measures, and provide operational insights through an interactive dashboard and management findings report.

The primary business objective is to identify service areas that frequently miss repair targets and assess how operational performance changes over the twelve-month reporting period.

## 2. Project Objectives

The main objectives of Phase 1 are:

- Establish a reliable and reproducible data ingestion process.
- Validate complaint records and maintain rejected-row information.
- Organise complaint data into analytical fact and dimension tables.
- Define service performance measures consistently.
- Analyse complaint resolution time and SLA compliance.
- Track daily complaints and open backlog.
- Identify and analyse major service incidents.
- Provide an interactive service analytics dashboard.
- Prepare a findings report with evidence-based recommendations.

## 3. Phase 1 Scope

### Included

- Twelve monthly complaint files covering November 2025 to October 2026.
- Monthly data ingestion and duplicate prevention.
- Data quality checks and rejected-row handling.
- Analytical warehouse development.
- Incident identification and analysis.
- SLA target and resolution-time analysis.
- Daily complaint and backlog reporting.
- Weekly complaint status reporting.
- Monthly regulatory reporting.
- Interactive dashboard.
- Management findings report.

### Excluded

- Forecasting and predictive modelling.
- Changes to the existing complaint register.
- Network infrastructure analysis requiring unavailable infrastructure data.
- Billing disputes in service performance measures.

Forecasting is planned for Release 2.0 and is not part of Phase 1.

## 4. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11+ |
| Analytical Database | DuckDB |
| Data Storage | Parquet |
| Data Processing | Pandas |
| Data Validation | Pandera |
| Dashboard | Streamlit |
| Visualization | Plotly |
| Testing | Pytest |
| CI/CD | GitHub Actions |
| Containerization | Docker |
| Configuration | Python-dotenv |

## 5. Repository Structure

```text
CivicPulse-Phase1/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── dashboard/
│   └── app.py
├── data/                              # Local only (gitignored for client data protection)
│   ├── raw/                           # Monthly KJSL CSVs & KJSL_complaints_targets.csv
│   └── processed/
│       └── civicpulse.duckdb          # Local DuckDB staging & run-log database
├── docs/
│   ├── Client Questions.docx
│   ├── design.docx
│   └── README.md
├── metrics/
├── notebooks/
├── pipeline/
│   ├── __init__.py
│   ├── ingest.py                      # DuckDB monthly CSV loader & run-log accounting
│   └── validate.py                    # Data validation module (placeholder pending PR merge)
│
├── sql/
├── tests/
│   ├── test_ingest.py                 # Ingestion, duplicate-load, and row-accounting tests
│   └── test_validation.py             # Pandera validation schema tests
│
├── Dockerfile
├── Makefile
├── pipeline.py                        # Pipeline CLI entry point (--file, --db, --force)
├── requirements.txt
├── .gitignore
└── README.md
```

### Directory Responsibilities

| Directory / File | Responsibility |
|---|---|
| `pipeline/` | Data ingestion (`ingest.py`) and validation (`validate.py`) modules |
| `sql/` | SQL queries and analytical transformations (upcoming) |
| `metrics/` | Centralised service performance calculations (upcoming) |
| `notebooks/` | Exploratory data analysis (upcoming) |
| `dashboard/` | Streamlit dashboard application (`app.py`, upcoming) |
| `tests/` | Automated ingestion and validation tests (`pytest`) |
| `data/` | Local gitignored data storage (`data/raw/` CSVs and `data/processed/civicpulse.duckdb`) |
| `docs/` | Project documentation and schema design |
| `.github/workflows/` | GitHub Actions CI automation |
| `pipeline.py` | Pipeline CLI entry point (`--file`, `--db`, `--force`) |
| `Dockerfile` | Python container configuration |
| `requirements.txt` | Python dependencies |
| `Makefile` | Common development commands |

> **Client Data Protection:** `/data/raw/`, `/data/clean/`, `/data/processed/`, `*.duckdb`, and `*.parquet` are excluded in `.gitignore`. Never commit or push raw client CSVs or DuckDB files to GitHub.

Some directories are reserved for upcoming implementation and may remain empty until their respective features are developed.

## 6. Core Functional Components

### 6.1 Data Ingestion

- Load twelve monthly files independently.
- Support loading months in any order.
- Prevent duplicate records during repeated loads.
- Maintain a run log for each ingestion.
- Record file name, rows read, rows loaded, rows set aside and execution time.

### 6.2 Data Validation

- Validate file structure and required columns.
- Validate complaint categories and service areas.
- Check date and status consistency.
- Identify invalid and inconsistent records.
- Preserve rejected records with reason codes.
- Ensure that:

  `Rows Read = Rows Loaded + Rows Set Aside`

### 6.3 Analytical Data Organisation

- Complaint fact table.
- Category dimension.
- Service-area dimension.
- Calendar dimension.
- Daily complaint summary table.

### 6.4 Service Performance Measures

- Registered complaints.
- Resolved complaints.
- Open complaints.
- Median resolution time.
- 90th percentile resolution time.
- SLA compliance percentage.
- Daily open backlog.
- Age of open complaints.
- Complaint-level and incident-level measures.

Each measure will have one documented definition and one central calculation.

### 6.5 Dashboard

The dashboard is planned to provide:

- Date filters.
- Complaint category filters.
- Service-area filters.
- Ranked service-area table.
- Daily complaint trends.
- Backlog trends.
- Service performance measures.

### 6.6 Findings Report

The management report will contain:

- No more than six charts.
- No more than three recommendations.
- Evidence-based operational analysis.
- A direct answer to the business question.
- Relevant limitations and assumptions.

## 7. Local Development Setup

### Prerequisites

- Python 3.11 or later.
- Git.
- Docker (for container execution).

### Clone the Repository

```bash
git clone https://github.com/rjraunak04/CivicPulse-Phase1.git

cd CivicPulse-Phase1
```

### Create a Virtual Environment

```bash
python -m venv .venv
```

### Activate the Environment

**Windows Git Bash:**

```bash
source .venv/Scripts/activate
```

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source .venv/bin/activate
```

### Upgrade pip

```bash
python -m pip install --upgrade pip
```

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Verify Dependencies

```bash
python -m pip check
```

## 8. Running the Pipeline (What to Do)

### Step 1: Stage Client Files Locally (Gitignored)

Place the monthly KJSL complaint CSV files (`KJSL_complaints_YYYY_MM.csv`) and `KJSL_complaints_targets.csv` inside `data/raw/`. Because `/data/raw/` and `/data/processed/` are excluded in `.gitignore`, raw consumer data and generated DuckDB files stay local on your machine.

### Step 2: Load One Monthly File into DuckDB

Run a single command via `pipeline.py` (or `python -m pipeline.ingest`):

```bash
python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv
```

Optional flags:

- `--db <path>`: Target DuckDB file (default: `data/processed/civicpulse.duckdb`).
- `--force`: Replace previously loaded rows for the same `source_file` instead of skipping.

Running `python pipeline.py` with no `--file` argument prints usage guidance and exits with status `0`.

### Step 3: How Ingestion & Row Accounting Work

For each monthly CSV file, `pipeline/ingest.py`:

1. Reads all 11 CSV columns as `VARCHAR` strings (`dtype=str`) so original date strings and phone/ID formatting are preserved without silent coercion.
2. Checks `ingestion_run_log` using the file name and SHA-256 `file_hash`. If already loaded (and `--force` is not set), it records a `SKIPPED_DUPLICATE` log row (`0/0/0`) without duplicating data.
3. Validates rows via `pipeline.validate.validate_complaints` when present (falling back to the matching built-in validator in `pipeline/ingest.py`), separating valid records from rejected records with `reason_codes`.
4. Persists all tables atomically in a single DuckDB transaction:
   - `raw_complaints`: Valid source rows + `source_file`, `source_row_num`, `loaded_at`.
   - `rejected_complaints`: Set-aside source rows + JSON `reason_codes`, `source_file`, `source_row_num`, `loaded_at`.
   - `ingestion_run_log`: One row per run recording `run_id`, `file_name`, `file_hash`, `rows_read`, `rows_loaded`, `rows_set_aside`, `accounting_reconciled`, `status`, `execution_time_sec`, and `loaded_at`, enforcing `rows_read == rows_loaded + rows_set_aside`.

### Step 4: Verify DuckDB Output & Run Log (PII-Safe)

Inspect the aggregate counts and run log without printing consumer personal information:

```bash
python -c "import duckdb; conn = duckdb.connect('data/processed/civicpulse.duckdb', read_only=True); print('raw:', conn.execute('SELECT COUNT(*) FROM raw_complaints').fetchone()[0]); print('rejected:', conn.execute('SELECT COUNT(*) FROM rejected_complaints').fetchone()[0]); print('log:', conn.execute('SELECT file_name, rows_read, rows_loaded, rows_set_aside, accounting_reconciled, status, execution_time_sec FROM ingestion_run_log').fetchall())"
```

## 9. Docker Configuration

A Dockerfile is included to define a Python 3.11-based application environment.

### Build the Docker Image

```bash
docker build -t civicpulse-phase1 .
```

### Run the Container

```bash
docker run --rm civicpulse-phase1
```

Docker image build and container execution have been successfully verified.

## 10. Testing

Automated tests are maintained in the `tests/` directory.

### Run Tests

```bash
python -m pytest -v
```

### Verify Dependencies

```bash
python -m pip check
```

### Verification Results

| Verification | Result |
|---|---|
| Python environment | `.venv` configured (Python 3.11+) |
| Pipeline CLI (`pipeline.py`) | Executed successfully (exit status `0`) |
| Single-file ingestion (`KJSL_complaints_2025_11.csv`) | `2101` read = `2068` loaded + `33` set aside (`CLOSE_BEFORE_REG`) |
| Automated tests (`python -m pytest -v`) | `8 passed` (`6` ingestion tests, `2` Pandera validation tests) |
| Dependency check (`python -m pip check`) | No broken requirements found |

Further tests will cover:

- Multi-month batch ingestion (all 12 monthly files).
- SQL star-schema transformations (`fact_complaints`, `fact_incidents`, `dim_*`).
- Service performance measures and SLA calculations.
- Dashboard functionality.

## 12. Development Status

**Current status: Single-file monthly ingestion with DuckDB run-log tracking implemented; warehouse, metrics, and dashboard development in progress.**

### Completed Activities

- GitHub repository, `.gitignore` client data protection, and GitHub Actions CI workflow established.
- Python virtual environment, dependencies, Dockerfile, and initial Pandera validation tests configured.
- DuckDB single-file monthly ingestion implemented in `pipeline/ingest.py` (`raw_complaints`, `rejected_complaints`, `ingestion_run_log`).
- CLI entry point wired in `pipeline.py` (`--file`, `--db`, `--force`) with SHA-256 duplicate-load prevention and `rows_read == rows_loaded + rows_set_aside` enforcement.
- Ingestion unit and integration tests added in `tests/test_ingest.py` and verified end-to-end on November 2025 data.

### Upcoming Development Activities

- Multi-month orchestration across all 12 monthly exports and `KJSL_complaints_targets.csv`.
- Merging the full `pipeline/validate.py` validation engine and removing the temporary fallback in `pipeline/ingest.py`.
- Analytical star-schema warehouse development (`sql/`).
- Centralised service metrics (`metrics/`).
- Interactive Streamlit dashboard (`dashboard/app.py`).
- Final management findings report and project review.

---
### 13. Database and Storage
-Reviewed the CivicPulse DuckDB database structure.
Worked on understanding the complaint data storage requirements.
-Worked with the following ingestion-related tables:
-raw_complaints
-rejected_complaints
-ingestion_run_log
-Prepared database schema documentation covering table structures and columns.
### 13.1.Repeat-Load Testing
-Developed a Pytest test to verify monthly CSV ingestion behaviour.
The test covers three scenarios:
### First Load: 
-Loads the CSV file and verifies the LOADED status.
### Second Load:
- Attempts to load the same file again and verifies the SKIPPED_DUPLICATE status.
### How to Run the Repeat-Load Test
### Activate the Python virtual environment:

```.\.venv\Scripts\Activate.ps1```

### Run the repeat-load test:

```py -3.11 -m pytest -v -s tests/test_repeat_load.py```
### 13.2 Expected Test Results

|Test Scenario|Expected Status|Expected Database Rows
|---|---|
|First Load|LOADED|3|
|Second Load|SKIPPED_DUPLICATE|3|

### 13.3 Test Validations
-Verified rows read, rows loaded, and rows set aside.
-Checked row accounting reconciliation.
-Verified duplicate-load prevention.
-Checked the final database row count after force reload.
### 13.4 Current Status
-Database schema documentation prepared.
-Repeat-load test implemented.
-First-load and duplicate-load scenarios tested.
-Force-reload scenario included.
**CivicPulse Phase 1 — Data Foundation and Service Analytics**

*LogicVeda Technologies | Internship Project | December 2026*
# CivicPulse-Phase1

CivicPulse Phase 1 - Data Foundation and Service Analytics for Kshipra Jal Seva Limited.

Loader (Data Loading): Athanti_Jaswanth

Checks (Data Validation): Ankur_Kumar_Jaiswal

Warehouse (Data Storage), Measures (Metrics and KPIs): Thummanapally_Shivani

Dashboard and Report (Data Visualization): Raghunath_kamlekar
