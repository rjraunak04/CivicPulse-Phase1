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
├── .streamlit/
│   └── config.toml                    # Streamlit theme & browser config (secrets stay gitignored)
│
├── dashboard/
│   ├── __init__.py
│   ├── app.py                         # Interactive Streamlit + Plotly dashboard UI
│   └── data.py                        # Non-PII data loading, normalization, and aggregations
├── data/                              # Local only (gitignored for client data protection)
├── docs/
├── metrics/
├── notebooks/
├── pipeline/
│   ├── __init__.py
│   ├── ingest.py                      # Monthly CSV ingestion into DuckDB
│   ├── rejects.py                     # Rejected-record persistence (excluding PII)
│   └── validate.py                    # Complaint validation engine
│
├── sql/
├── tests/
│   ├── test_dashboard.py
│   ├── test_ingest.py
│   ├── test_rejects.py
│   └── test_validation.py
│
├── app.py                             # Root Streamlit entry point (`streamlit run app.py`)
├── Dockerfile
├── Makefile
├── pipeline.py                        # Pipeline CLI entry point (`--file`, `--db`, `--force`)
├── requirements.txt
├── .gitignore
└── README.md
```

### Directory Responsibilities

| Directory / File | Responsibility |
|---|---|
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
| `Makefile` | Common development commands |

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

## 8. Running the Pipeline & Dashboard

### 8.1 Ingestion Pipeline

Load a monthly CSV file into DuckDB (`data/processed/civicpulse.duckdb`):

```bash
python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv
```

Or run the module directly (`python -m pipeline.ingest --file ...`). Running `python pipeline.py` without `--file` prints usage guidance and exits cleanly.

### 8.2 Running the Streamlit Dashboard Locally

```bash
streamlit run app.py
```

When `data/processed/civicpulse.duckdb` exists locally, the app automatically loads non-PII columns from `raw_complaints` (stripping `CONSUMER`, `MOBILE`, and `LOCALITY` at load time) and displays date, complaint category, and service-area filters alongside the ranked service-area table and trend charts.

### 8.3 Publishing Publicly on Streamlit Community Cloud

Because `/data/raw/`, `/data/processed/`, and `*.duckdb` stay excluded in `.gitignore`, the deployed app never requires committing client data to GitHub:

1. Push your branch to GitHub (`https://github.com/rjraunak04/CivicPulse-Phase1`).
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io) → **Create app** → select the repository, branch, and **Main file path:** `app.py`.
3. Provide data to the deployed app using **either**:
   - **Streamlit Secrets (`DATA_URL`):** In the app's **Settings → Secrets**, set `DATA_URL = "https://..."` pointing to an unlisted/private `.duckdb`, `.parquet`, or `.csv` file, **or**
   - **Sidebar Upload:** Leave `DATA_URL` unset and upload one or multiple `.duckdb`, `.parquet`, or `.csv` files (for example, all 12 monthly CSVs at once) directly in the dashboard sidebar from any browser or device.
4. Open the generated `https://*.streamlit.app` URL from another device or an incognito browser to confirm it loads without logging into your laptop.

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

### Initial Verification Results

| Verification | Result |
|---|---|
| Python environment | Python 3.12.10 configured |
| Pipeline stub | Executed successfully |
| Pipeline exit status | 0 |
| Pandera validation tests | 2 passed |
| Dependency check | No broken requirements found |
| Docker image build | Successful |
| Docker container execution | Successful |

Further tests will cover:

- Monthly ingestion.
- Duplicate prevention.
- Row accounting.
- SQL transformations.
- Service performance measures.
- SLA calculations.
- Dashboard functionality.

## 12. Development Status

**Current status: Initial project setup completed; Phase 1 development in progress.**

### Completed Setup Activities

- GitHub repository established.
- Python 3.12.10 virtual environment configured.
- Initial dependencies installed.
- DuckDB and Parquet functional test completed.
- Initial Pandera validation tests completed.
- Dockerfile added.
- Pipeline entry-point stub implemented.
- Pipeline execution verified successfully.
- Docker image build and container execution verified.
- GitHub Actions workflow added.
- Initial project setup changes committed and pushed.

### Upcoming Development Activities

- Monthly data ingestion implementation.
- Data validation and rejected-row handling.
- Analytical warehouse development.
- Centralised service metrics.
- Interactive dashboard development.
- Final findings report and project review.

---

**CivicPulse Phase 1 — Data Foundation and Service Analytics**

*LogicVeda Technologies | Internship Project | December 2026*
# CivicPulse-Phase1

CivicPulse Phase 1 - Data Foundation and Service Analytics for Kshipra Jal Seva Limited.

Loader (Data Loading): Athanti_Jaswanth

Checks (Data Validation): Ankur_Kumar_Jaiswal

Warehouse (Data Storage), Measures (Metrics and KPIs): Thummanapally_Shivani

Dashboard and Report (Data Visualization): Raghunath_kamlekar
