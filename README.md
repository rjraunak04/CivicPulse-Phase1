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
| Data Processing | Polars / Pandas |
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
├── data/
├── docs/
├── metrics/
├── notebooks/
├── pipeline/
├── sql/
│
├── tests/
│   └── test_validation.py
│
├── Dockerfile
├── Makefile
├── pipeline.py
├── requirements.txt
├── .gitignore
└── README.md
```

### Directory Responsibilities

| Directory / File | Responsibility |
|---|---|
| `pipeline/` | Data ingestion and validation modules |
| `sql/` | SQL queries and analytical transformations |
| `metrics/` | Centralised service performance calculations |
| `notebooks/` | Exploratory data analysis |
| `dashboard/` | Streamlit dashboard application |
| `tests/` | Automated tests |
| `data/` | Data storage; client data is excluded from Git |
| `docs/` | Project documentation |
| `.github/workflows/` | GitHub Actions automation |
| `pipeline.py` | Initial pipeline entry point |
| `Dockerfile` | Python container configuration |
| `requirements.txt` | Python dependencies |
| `Makefile` | Common development commands |

Some directories are reserved for upcoming implementation and may remain empty until their respective features are developed.

## 6. Core Functional Requirements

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

Install the following tools:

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

## 8. Running the Pipeline

The project currently includes an initial pipeline entry-point stub.

Run it with:

```bash
python pipeline.py
```

Expected output:

```text
CivicPulse Phase 1 pipeline started successfully.
Pipeline stub executed. No errors.
```

**Current implementation note:** This is an initial execution stub. Production data ingestion, transformation and validation orchestration will be implemented in subsequent development stages.

## 9. Docker Configuration

A Dockerfile is included to define a Python 3.11-based application environment.

Build the image:

```bash
docker build -t civicpulse-phase1 .
```

Run the container:

```bash
docker run --rm civicpulse-phase1
```

Docker image build and container execution should be verified in an environment with Docker Engine available.

## 10. Testing

Automated tests are maintained in the `tests/` directory.

Run the test suite using:

```bash
python -m pytest -v
```

Verify installed dependencies:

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
| Dockerfile | Added; image build verification pending |

Further tests will cover:

- Monthly ingestion.
- Duplicate prevention.
- Row accounting.
- SQL transformations.
- Service performance measures.
- SLA calculations.
- Dashboard functionality.

## 11. GitHub Collaboration Workflow

The project follows a branch-based collaboration workflow.

- Each team member works on an individual branch.
- Direct commits to the `main` branch are avoided.
- Changes are submitted through Pull Requests.
- Pull Requests are reviewed before merging.
- Automated tests are run through GitHub Actions.
- Each member contributes through their own GitHub account.

### Proposed Team Branch Allocation

| Member | Feature Branch | Responsibility |
|---|---|---|
| Member 1 — Project Lead | `chore/project-setup` | Python environment, Dockerfile, pipeline stub and initial project setup |
| Member 2 | `feat/data-ingestion` | Monthly data loading and ingestion logic |
| Member 3 | `feat/data-validation` | Data quality checks, schema validation and validation tests |
| Member 4 | `feat/analytics-dashboard` | Analytical metrics and Streamlit dashboard |

Each member should commit and push changes to their assigned branch. Changes should be integrated into `main` through reviewed Pull Requests.

## 12. Data Protection and Security

Data confidentiality is mandatory.

- Raw client data must never be committed to Git.
- Personal information must not appear in dashboards, reports, logs or screenshots.
- Credentials, passwords and API keys must never be committed.
- Raw source files must never be modified manually.
- Data corrections must be implemented through documented code-based rules.
- Client documents and confidential materials must not be published in the repository.

## 13. Project Acceptance Criteria

The project will be evaluated against the following acceptance requirements:

1. All twelve monthly files are accounted for.
2. Every file satisfies the row-accounting condition.
3. Repeated monthly loads do not change the results.
4. Dashboard figures can be reproduced using SQL queries.
5. Complaint and incident counts can be verified.
6. Regulatory figures can be reproduced from loaded data.
7. Previously filed regulatory returns remain unchanged after subsequent monthly loads.
8. No personal data appears outside raw files.
9. The complete pipeline can be rebuilt from raw files using one command.
10. The business question is answered with verifiable evidence.
11. The client walkthrough and acceptance review are completed successfully.

These are overall Phase 1 acceptance targets, not claims that all production features are already implemented.

## 14. Development Status

**Current status: Initial project setup completed; Phase 1 development in progress.**

### Completed Setup Activities

- GitHub repository established.
- Individual project setup branch created.
- Python 3.12.10 virtual environment configured.
- Initial dependencies installed.
- DuckDB and Parquet functional test completed.
- Initial Pandera validation tests completed.
- Dockerfile added.
- Pipeline entry-point stub implemented.
- Pipeline execution verified successfully.
- GitHub Actions workflow added.
- Initial project setup changes committed and pushed.

### Upcoming Development Activities

- Monthly data ingestion implementation.
- Data validation and rejected-row handling.
- Analytical warehouse development.
- Centralised service metrics.
- Interactive dashboard development.
- Final findings report and project review.

## 15. Team Contributions

Each team member's responsibilities, implementation work, Pull Requests, reviews and contributions will be documented as the project progresses.

All members are expected to understand the overall project and demonstrate their individual contributions during the final review.

---

**CivicPulse Phase 1 — Data Foundation and Service Analytics**

*LogicVeda Technologies | Internship Project | December 2026*