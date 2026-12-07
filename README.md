# CivicPulse Phase 1

**Data Foundation and Service Analytics for Kshipra Jal Seva Limited**

**Project:** CivicPulse
**Release:** Phase 1 — v1.0.0
**Client:** Kshipra Jal Seva Limited, Ujjain


---

## 1. Project Overview

CivicPulse Phase 1 focuses on building a reliable data foundation and service analytics platform for Kshipra Jal Seva Limited.

The project aims to organise the client's monthly complaint register exports, establish consistent data quality and business rules, calculate service performance measures, and provide operational insights through an interactive dashboard and management findings report.

The primary business objective is to identify which zones miss the leak repair target most often and determine whether performance is improving or deteriorating over the twelve-month period.

## 2. Project Objectives

The main objectives of Phase 1 are:

- Establish a reliable and reproducible data ingestion process.
- Validate complaint records and maintain a record of rejected rows.
- Organise complaint data into analytical fact and dimension tables.
- Define service performance measures consistently.
- Analyse complaint resolution time and SLA compliance.
- Track daily complaints and open backlog.
- Identify and analyse burst-main incidents.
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
- Monthly regulatory return.
- Interactive dashboard.
- Management findings report.

### Excluded

- Forecasting and predictive modelling.
- Changes to the client's existing complaint register.
- Network infrastructure analysis involving unavailable pipe, valve and pressure data.
- Billing disputes in service performance measures.

Forecasting is planned for Release 2.0 and is not part of Phase 1.

## 4. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11+ |
| Analytical Database | DuckDB |
| Data Storage | Parquet |
| Data Processing | Polars or Pandas |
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
├── pipeline/
│   ├── ingest.py
│   └── validate.py
│
├── sql/
│
├── metrics/
│
├── notebooks/
│
├── dashboard/
│
├── tests/
│
├── data/
│   ├── raw/
│   └── clean/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── Makefile
├── requirements.txt
├── .gitignore
└── README.md
```

### Directory Responsibilities

| Directory | Responsibility |
|---|---|
| `pipeline/` | Monthly ingestion and data validation |
| `sql/` | Documented SQL queries and analytical tables |
| `metrics/` | Centralised service performance calculations |
| `notebooks/` | Exploratory data analysis |
| `dashboard/` | Streamlit dashboard application |
| `tests/` | Automated tests |
| `data/raw/` | Original client data files |
| `data/clean/` | Validated and transformed data |
| `.github/workflows/` | GitHub Actions automation |

Raw and client-derived data files are excluded from Git version control.

## 6. Client Business Rules

The following rules are specified in the Kshipra Jal Seva Limited BRD v1.0:

1. A complaint belongs to the month in which it was registered.
2. The resolution clock starts at registration.
3. Working hours are 10:00 AM to 5:30 PM, Monday to Saturday.
4. Billing complaints are excluded from service performance measures.
5. Complaints without a zone are reported under `Unallocated`.
6. Records marked `TEST` are not treated as complaints.
7. The same complaint logged through multiple channels is counted as one complaint.
8. Percentages are displayed to one decimal place; regulatory returns use whole numbers.
9. Reopened complaints retain their original registration time.
10. Original raw files must never be modified.

The resolution clock stopping point and other unresolved business rules will be finalised through client clarification.

## 7. Core Functional Requirements

### 7.1 Data Ingestion

- Load twelve monthly files independently.
- Support loading months in any order.
- Prevent duplicate records during repeated loads.
- Maintain a run log for each ingestion.
- Record file name, rows read, rows loaded, rows set aside and execution time.

### 7.2 Data Validation

- Validate file structure and required columns.
- Validate complaint categories and zones.
- Check date and status consistency.
- Identify invalid and inconsistent records.
- Preserve rejected records with reason codes.
- Ensure that:

  `Rows Read = Rows Loaded + Rows Set Aside`

### 7.3 Analytical Data Organisation

- Complaint fact table.
- Category dimension.
- Zone dimension.
- Calendar dimension.
- Daily complaint summary table.

### 7.4 Service Performance Measures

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

### 7.5 Dashboard

The dashboard will provide:

- Date filters.
- Complaint category filters.
- Zone filters.
- Ranked zone table.
- Daily complaint trends.
- Backlog trends.
- Service performance measures.

### 7.6 Findings Report

The management report will contain:

- No more than six charts.
- No more than three recommendations.
- Evidence-based analysis of leak repair performance.
- A direct answer to the client's business question.
- Relevant limitations and assumptions.

## 8. Local Development Setup

### Prerequisites

Install the following tools:

- Python 3.11 or later.
- Git.
- Docker.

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

## 9. Testing

Automated tests will be maintained in the `tests/` directory.

Run the test suite using:

```bash
python -m pytest
```

Tests will cover:

- Data validation rules.
- Monthly ingestion.
- Duplicate prevention.
- Row accounting.
- SQL transformations.
- Service performance measures.
- SLA calculations.
- Dashboard-related functionality.

## 10. GitHub Collaboration Workflow

The project follows a branch-based collaboration workflow.

- Each team member works on an individual feature branch.
- Direct commits to the `main` branch are not permitted.
- All changes must be submitted through Pull Requests.
- Pull Requests require review and approval.
- Automated tests must run for every Pull Request.
- Each member must contribute code through their own GitHub account.

Example branch naming:

```text
feature/ingestion
feature/validation
feature/warehouse
feature/metrics
feature/dashboard
```

## 11. Data Protection and Security

Client data confidentiality is mandatory.

- Raw client data must never be committed to Git.
- Consumer names and phone numbers must not appear outside raw files.
- Personal information must not appear in dashboards, reports, logs or screenshots.
- Credentials, passwords and API keys must never be committed.
- Raw source files must never be modified manually.
- Data corrections must be implemented through documented code-based rules.
- Client documents and confidential materials must not be published in the repository.

## 12. Project Acceptance Criteria

The project will be evaluated against the following acceptance requirements:

1. All twelve monthly files are accounted for.
2. Every file satisfies the row-accounting condition.
3. Repeated monthly loads do not change the results.
4. Dashboard figures can be reproduced using SQL queries.
5. Complaint and incident counts can be verified.
6. Regulatory figures can be reproduced from loaded data.
7. Previously filed regulatory returns remain unchanged after subsequent monthly loads.
8. No personal data appears outside raw files.
9. The pipeline can be rebuilt from raw files using one command.
10. The client's business question is answered with verifiable evidence.
11. The client walkthrough and acceptance review are completed successfully.

## 13. Development Status

**Current status: Development in progress.**

Completed initial setup activities:

- GitHub repository created.
- Python virtual environment configured.
- Initial dependencies installed.
- DuckDB and Parquet functional test completed.
- Initial Pandera validation test completed.
- Project directory structure created.
- GitHub collaboration workflow initiated.

The production ingestion pipeline, analytical warehouse, centralised metrics, dashboard and final findings report remain under development.

## 14. Team Contributions

Each team member's responsibilities, implementation work, Pull Requests, reviews and contributions will be documented as the project progresses.

All members are expected to understand the overall project and demonstrate their individual contributions during the final review.

---

**CivicPulse Phase 1 — Data Foundation and Service Analytics**

*LogicVeda Technologies | Internship Project | December 2026*