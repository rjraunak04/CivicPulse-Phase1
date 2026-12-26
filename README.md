# CivicPulse Phase 1

**Data Foundation and Service Analytics Platform**

| Project Detail | Information |
|---|---|
| Project | CivicPulse |
| Release | Phase 1 — v1.0.0 |
| Organisation | LogicVeda Technologies |
| Project Period | December 2026 |
| Client Use Case | Kshipra Jal Seva Limited |

---

## 1. Project Overview

CivicPulse Phase 1 focuses on establishing a reliable data foundation and service analytics platform for a service operations use case.

The project organises monthly complaint register exports, establishes consistent data quality checks, maintains rejected-record information, and prepares a foundation for analytical data structures, service performance measures, and operational dashboards.

The primary business objective is to identify service areas that frequently miss repair targets and assess how operational performance changes over the twelve-month reporting period.

## 2. Project Objectives

The main objectives of Phase 1 are:

- Establish a reliable and reproducible data ingestion process.
- Validate complaint records and maintain rejected-record information.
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
- Data quality checks and rejected-record handling.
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
| Data Validation | Python validation module |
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
├── .streamlit/
│   └── config.toml                    # Streamlit theme & browser config (secrets stay gitignored)
│
├── dashboard/
│   └── app.py
│
├── data/                          # Local-only data
│   ├── raw/                       # Monthly source CSV files
│   ├── clean/
│   └── processed/                 # DuckDB database and outputs
│
│   ├── __init__.py
│   ├── app.py                         # Interactive Streamlit + Plotly dashboard UI
│   └── data.py                        # Non-PII data loading, normalization, and aggregations
├── data/                              # Local only (gitignored for client data protection)
├── docs/
│   ├── Client Questions.docx
│   ├── design.docx
│   └── README.md
│
├── metrics/
├── notebooks/
│
├── pipeline/
│   ├── __init__.py
│   ├── ingest.py                  # Monthly ingestion and accounting
│   ├── validate.py                # Complaint validation
│   └── rejects.py                 # Rejection persistence
│   ├── ingest.py                      # Monthly CSV ingestion into DuckDB
│   ├── rejects.py                     # Rejected-record persistence (excluding PII)
│   └── validate.py                    # Complaint validation engine
│
├── sql/
│
├── tests/
│   ├── test_ingest.py
│   ├── test_repeat_load.py
│   ├── test_dashboard.py
│   ├── test_ingest.py
│   ├── test_rejects.py
│   └── test_validation.py
│
├── app.py                             # Root Streamlit entry point (`streamlit run app.py`)
├── Dockerfile
├── Makefile
├── pipeline.py                    # Pipeline CLI
├── pipeline.py                        # Pipeline CLI entry point (`--file`, `--db`, `--force`)
├── requirements.txt
└── .gitignore
```

Some directories are reserved for upcoming implementation and may remain empty until their respective features are developed.

### Directory Responsibilities

| Directory / File | Responsibility |
|---|---|
| `pipeline/` | Monthly ingestion, validation and rejection persistence |
| `pipeline.py` | Pipeline CLI entry point |
| `tests/` | Automated ingestion, validation and repeat-load tests |
| `data/` | Local data storage |
| `sql/` | SQL queries and analytical transformations |
| `metrics/` | Centralised service performance calculations |
| `notebooks/` | Exploratory data analysis |
| `dashboard/` | Streamlit dashboard |
| `docs/` | Project documentation and schema design |
| `.github/workflows/` | GitHub Actions CI automation |
| `app.py` | Root Streamlit entry point for local launch and Streamlit Community Cloud |
| `dashboard/` | Streamlit UI (`app.py`) and non-PII analytics/normalization layer (`data.py`) |
| `pipeline/` | Data ingestion (`ingest.py`), validation (`validate.py`), and rejects (`rejects.py`) |
| `sql/` | SQL queries and analytical transformations |
| `metrics/` | Centralised service performance calculations |
| `notebooks/` | Exploratory data analysis |
| `tests/` | Automated ingestion, validation, rejects, and dashboard tests |
| `data/` | Local gitignored data storage (`data/raw/` CSVs and `data/processed/civicpulse.duckdb`) |
| `docs/` | Project documentation |
| `.github/workflows/` | GitHub Actions automation |
| `pipeline.py` | Pipeline CLI entry point |
| `Dockerfile` | Python container configuration |
| `requirements.txt` | Python dependencies |

### Client Data Protection

The following paths and file types are excluded through `.gitignore`:

- `/data/raw/`
- `/data/clean/`
- `/data/processed/`
- `*.duckdb`
- `*.parquet`

**Never commit or push raw client CSV files, consumer personal information, or local database files to GitHub.**

## 6. Core Functional Components

### 6.1 Data Ingestion

The ingestion module supports:

- Loading monthly CSV files independently.
- Preserving original source values.
- Preventing duplicate ingestion.
- Supporting force reload when required.
- Maintaining an ingestion run log.
- Recording file name, row counts, execution time and status.
- Maintaining row-accounting reconciliation.

The ingestion process uses DuckDB for persistence.

### 6.2 Data Validation

The validation module is responsible for:

- Checking required source columns.
- Validating complaint records.
- Identifying missing and inconsistent values.
- Checking date and status consistency.
- Separating valid and invalid records.
- Assigning rejection reason codes.
- Preserving source file and physical CSV row information.

The validation process uses the authoritative implementation in `pipeline/validate.py`.

### 6.3 Rejected-Record Persistence

Rejected records are persisted separately from valid complaint records.

The rejection architecture uses:

| Table | Responsibility |
|---|---|
| `rejected_records` | Stores rejected-record information |
| `rejection_reasons` | Stores associated rejection reason information |

The implementation maintains source-file information, source row information and rejection reason codes.

Consumer personal information such as `CONSUMER` and `MOBILE` is excluded from rejected-record persistence.

### 6.4 Row Accounting

The ingestion pipeline maintains the following reconciliation:

```text
Rows Read = Rows Loaded + Rows Set Aside
```

Every ingestion result is checked against this accounting rule.

### 6.5 Analytical Data Organisation

The planned analytical warehouse includes:

- Complaint fact table.
- Category dimension.
- Service-area dimension.
- Calendar dimension.
- Daily complaint summary table.

### 6.6 Service Performance Measures

Planned service measures include:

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

### 6.7 Dashboard

The dashboard is planned to provide:

- Date filters.
- Complaint category filters.
- Service-area filters.
- Ranked service-area table.
- Daily complaint trends.
- Backlog trends.
- Service performance measures.

### 6.8 Findings Report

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

## 8. Running the Pipeline & Dashboard

### Step 1: Stage Client Files Locally

Place the monthly KJSL complaint CSV files (`KJSL_complaints_YYYY_MM.csv`) and `KJSL_complaints_targets.csv` inside:

```text
data/raw/
```

These files must remain local and must not be committed to GitHub.

### Step 2: Load One Monthly File into DuckDB

Run:

```bash
python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv
```

Optional flags:

- `--db <path>`: Target DuckDB file. Default: `data/processed/civicpulse.duckdb`.
- `--force`: Reload a previously loaded source file instead of skipping it.

Running `python pipeline.py` without a file argument prints usage guidance.

### Step 3: Ingestion and Duplicate Prevention

For each monthly CSV file, the ingestion module:

1. Reads source records while preserving original string values.
2. Checks the ingestion run log and file identity to prevent duplicate loads.
3. Skips previously loaded files unless force reload is requested.
4. Validates records through `pipeline.validate.validate_complaints`.
5. Separates valid records from rejected records.
6. Assigns rejection reason codes.
7. Persists valid records, rejected records, rejection reasons and run-log information transactionally.

### Step 4: Database Tables

The ingestion process maintains the following tables:

| Table | Description |
|---|---|
| `raw_complaints` | Valid complaint records |
| `rejected_records` | Rejected complaint records |
| `rejection_reasons` | Rejection reason information |
| `ingestion_run_log` | Ingestion execution and accounting information |

The ingestion run log tracks information such as:

- Run ID.
- File name.
- File hash.
- Rows read.
- Rows loaded.
- Rows set aside.
- Accounting reconciliation.
- Execution time.
- Ingestion status.

### Step 5: Verify Database Output

Use aggregate queries rather than printing consumer information.

```bash
python -c "import duckdb; conn=duckdb.connect('data/processed/civicpulse.duckdb', read_only=True); print('Raw:', conn.execute('SELECT COUNT(*) FROM raw_complaints').fetchone()[0]); print('Rejected:', conn.execute('SELECT COUNT(*) FROM rejected_records').fetchone()[0]); print('Reasons:', conn.execute('SELECT COUNT(*) FROM rejection_reasons').fetchone()[0]); print('Runs:', conn.execute('SELECT COUNT(*) FROM ingestion_run_log').fetchone()[0])"
```

## 9. Docker Configuration

A Dockerfile is included to define the Python application environment.

The Docker image copies the pipeline package and CLI entry point:

```dockerfile
COPY pipeline/ ./pipeline/
COPY pipeline.py .
```

This ensures that the ingestion, validation and rejection modules are included in the container build context.

### Build the Docker Image

```bash
docker build -t civicpulse-phase1 .
```

### Run the Container

```bash
docker run --rm civicpulse-phase1
```

Docker build and runtime verification should be completed against the current integrated branch before marking container execution as verified.

## 10. Testing

Automated tests are maintained in the `tests/` directory.

### Run the Complete Test Suite

```bash
python -m pytest -v
```

### Run Ingestion Tests

```bash
python -m pytest -v tests/test_ingest.py
```

### Run Repeat-Load Test

```bash
python -m pytest -v tests/test_repeat_load.py
```

### Run Validation Tests

```bash
python -m pytest -v tests/test_validation.py
```

### Verification Results

Latest recorded local verification for the integrated branch:

| Verification | Result |
|---|---|
| Python environment | Python 3.12.10 |
| Pipeline CLI | Successful local execution |
| Monthly ingestion | Verified |
| Duplicate prevention | Verified |
| Rejected-record persistence | Verified |
| PII exclusion from rejected records | Verified |
| Row accounting | Verified |
| Repeat-load test | 1 passed |
| Complete automated test suite | 10 passed |

The complete test suite was executed using:

```bash
python -m pytest -v
```

Result:

```text
10 passed in 5.52s
```

### Additional Testing Planned

Further testing will cover:

- Multi-month batch ingestion across all twelve monthly files.
- Forward and reverse ingestion-order consistency.
- Duplicate-key verification.
- SQL star-schema transformations.
- Service performance measures and SLA calculations.
- Dashboard functionality.

## 11. Development Status

**Current status: Monthly ingestion, validation, rejected-record persistence, duplicate prevention and repeat-load testing implemented and locally verified.**

### Completed Activities

- GitHub repository and client-data protection rules established.
- Python virtual environment and dependencies configured.
- DuckDB ingestion implemented.
- Pipeline CLI integrated.
- Duplicate-load prevention implemented.
- Row-accounting reconciliation implemented.
- Validation module integrated.
- Rejected-record persistence implemented.
- Rejection reason tracking implemented.
- PII protection for rejected records verified.
- Repeat-load test implemented and verified.
- Complete automated test suite executed successfully.

### Upcoming Development Activities

- Multi-month orchestration across all twelve monthly exports.
- Analytical star-schema warehouse development.
- Centralised service metrics.
- Incident identification and analysis.
- Interactive Streamlit dashboard.
- Final management findings report and project review.

## 12. Database and Storage

The ingestion database is maintained using DuckDB.

The primary ingestion-related tables are:

- `raw_complaints`
- `rejected_records`
- `rejection_reasons`
- `ingestion_run_log`

The database supports valid complaint storage, rejected-record tracking, rejection reason analysis and ingestion execution monitoring.

Database files remain local and are excluded from Git tracking.

## 13. Repeat-Load Testing

The repeat-load test verifies that processing the same monthly CSV file multiple times does not create duplicate complaint records.

Test file:

```text
tests/test_repeat_load.py
```

### Scenario 1: First Load

- A sample monthly CSV is created.
- The ingestion pipeline processes the file.
- The expected status is `LOADED`.
- Three valid records are inserted.
- Row accounting is verified.

### Scenario 2: Second Load

- The same CSV file is processed again.
- The expected status is `SKIPPED_DUPLICATE`.
- No additional complaint records are inserted.
- Database record counts remain unchanged.

### Additional Assertions

The test also verifies:

- Rejected-record count.
- Rejection reason count.
- Ingestion run-log count.
- Rows read, loaded and set aside.
- Accounting reconciliation.

### Run the Repeat-Load Test

```bash
python -m pytest -v tests/test_repeat_load.py
```

### Expected Results

| Test Scenario | Expected Status | Expected Raw Records |
|---|---|---:|
| First Load | `LOADED` | 3 |
| Second Load | `SKIPPED_DUPLICATE` | 3 |

The verified test result is:

```text
1 passed
```

## 14. Team Contributions

| Team Member | Responsibility |
|---|---|
| Athanti Jaswanth | Loader — Data Loading |
| Ankur Kumar Jaiswal | Checks — Data Validation |
| Thummanapally Shivani | Warehouse — Data Storage, Measures and KPIs |
| Raghunath Kamlekar | Dashboard and Report — Data Visualization |

## 15. Project Information

**CivicPulse Phase 1 — Data Foundation and Service Analytics**

LogicVeda Technologies | Internship Project | December 2026

---

**Repository:** [CivicPulse-Phase1](https://github.com/rjraunak04/CivicPulse-Phase1)

**Release:** v1.0.0