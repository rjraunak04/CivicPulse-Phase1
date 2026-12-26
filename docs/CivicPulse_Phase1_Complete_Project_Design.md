# CivicPulse Phase 1 — Unified Project Design

**Project:** Service Analytics Platform for Kshipra Jal Seva Limited (KJSL)  
**Organisation:** LogicVeda Technologies  
**Release:** Phase 1 — v1.0.0  
**Reporting Period:** November 2025 – October 2026  
**Document Status:** Consolidated Technical Design

---

## 1. Executive Overview

CivicPulse Phase 1 establishes a reliable data foundation for analysing KJSL customer complaints and service operations.

The project combines four major workstreams:

1. **Data Loading:** Monthly source-file ingestion and batch orchestration.
2. **Data Validation:** Data-quality checks, warning/rejection classification and rejected-record persistence.
3. **Data Warehouse and KPIs:** Analytical data organisation, service metrics and performance calculations.
4. **Dashboard and Reporting:** Interactive visualisation and management findings.

The primary business question is:

> Which service areas frequently miss repair targets, and how does operational performance change across the twelve-month reporting period?

The project aims to preserve source data, make processing auditable, prevent duplicate ingestion, protect personal information and distinguish verified results from unresolved business assumptions.

## 2. Business Objectives and Scope

### 2.1 Objectives

- Establish reproducible ingestion of twelve monthly complaint exports.
- Validate complaint records and retain rejected records with reason codes.
- Maintain file-level row accounting and ingestion history.
- Develop an analytical data model.
- Define consistent service-performance measures.
- Analyse resolution time, SLA compliance and open backlog.
- Identify major service incidents.
- Provide an interactive dashboard.
- Prepare evidence-based management recommendations.

### 2.2 Included in Phase 1

- Twelve monthly complaint files from November 2025 to October 2026.
- Monthly ingestion and duplicate-file prevention.
- Data validation and rejected-record handling.
- Analytical warehouse design.
- Incident identification and analysis.
- SLA and resolution-time analysis.
- Daily complaint and backlog reporting.
- Weekly complaint status reporting.
- Monthly reporting.
- Dashboard and management findings report.

### 2.3 Excluded from Phase 1

- Predictive forecasting.
- Modifications to the original complaint register.
- Network infrastructure analysis without supporting infrastructure data.
- Billing disputes in service-performance measures.

Forecasting is planned for a later release.

## 3. Team Responsibilities

| Team Member | Workstream | Responsibility |
|---|---|---|
| Athanti Jaswanth | Loader | Data loading and ingestion |
| Ankur Kumar Jaiswal | Checks | Data validation and quality |
| Thummanapally Shivani | Warehouse | Data storage, measures and KPIs |
| Raghunath Kamlekar | Dashboard and Report | Data visualisation and reporting |

Each workstream has a defined responsibility. Integration must be verified before describing all components as production-ready.

## 4. End-to-End System Architecture

```text
12 Monthly KJSL Complaint CSV Files
                 |
                 v
       File Discovery and Checks
                 |
                 v
        Monthly Ingestion Runner
                 |
                 v
        Source Structure Checks
                 |
                 v
         Row-Level Validation
            /          \
           /            \
          v              v
    Valid Records    Rejected Records
          |              |
          v              v
   DuckDB Raw Table   Reject Tables
          |           + Reason Codes
          \              /
           \            /
            v          v
       Ingestion Run Log
       + Row Reconciliation
                 |
                 v
       Analytical Data Warehouse
                 |
                 v
       Central KPI Calculation
                 |
                 v
       Streamlit Dashboard
                 |
                 v
       Management Findings Report
```

The ingestion, validation and rejection-persistence path is implemented in the available code. Warehouse, KPI and dashboard components are part of the overall project design; their integration and production status must be independently verified.

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Programming Language | Python 3.11+ |
| Data Processing | Pandas |
| Analytical Database | DuckDB |
| Analytical Storage | Parquet |
| Validation | Python validation module |
| Dashboard | Streamlit |
| Visualisation | Plotly |
| Testing | Pytest |
| CI/CD | GitHub Actions |
| Containerisation | Docker |
| Query Language | SQL |

The verified ingestion development environment used Python 3.12.10.

## 6. Source Data and Privacy

### 6.1 Expected Source Columns

```text
COMP_NO
REG_DT
CLOSE_DT
COMP_TYPE
ZONE
STATUS
SOURCE
CONSUMER
MOBILE
LOCALITY
RESOLVED_DT
```

The ingestion implementation reads source fields as strings to preserve original values, date representations and leading zeroes.

### 6.2 Data Protection Rules

- Original source CSV files must not be modified.
- Source values must not be silently corrected or overwritten.
- Raw client files and local database files must not be committed to Git.
- Consumer names and mobile numbers must not appear in logs, reports, screenshots or version control.
- Rejected-record persistence must exclude `CONSUMER` and `MOBILE`.
- Source filename and physical row number provide a reference to the original raw record.
- Access to raw client files must remain restricted.

The `.gitignore` rules protect local raw and processed data and database artifacts.

## 7. Data Ingestion

### 7.1 Monthly Ingestion

Main implementation:

```text
pipeline/ingest.py
```

Responsibilities:

1. Read one monthly CSV file.
2. Preserve original source values.
3. Calculate the file's SHA-256 hash.
4. Check whether the filename or file content has already been loaded.
5. Validate records through the authoritative validation module.
6. Insert valid records into `raw_complaints`.
7. Persist rejected records and their reason codes.
8. Record ingestion metadata.
9. Maintain transactional consistency.

A previously loaded file is marked `SKIPPED_DUPLICATE` unless force reload is requested.

### 7.2 Twelve-Month Batch Ingestion

Main implementation:

```text
pipeline/batch_ingest.py
```

Features:

- Requires exactly twelve monthly CSV files.
- Discovers files in deterministic filename order.
- Supports forward and reverse ingestion.
- Uses the same monthly ingestion function.
- Checks successful and skipped file statuses.
- Verifies twelve distinct successful monthly loads.
- Audits duplicate complaint IDs without deleting records.

### 7.3 Run One Monthly File

```bash
python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv
```

Optional arguments:

- `--db`: Target DuckDB database path.
- `--force`: Reload an already processed source file.

### 7.4 Run All Twelve Monthly Files

```bash
python -m pipeline.batch_ingest --input-dir data/raw --db data/processed/civicpulse.duckdb
```

### 7.5 Reverse-Order Testing

```bash
python -m pipeline.batch_ingest --input-dir data/raw --db data/processed/civicpulse_reverse.duckdb --reverse
```

The input directory must contain exactly the twelve monthly complaint CSV files. The separate targets file should not be included in this batch directory.

## 8. Data Validation and Quality Checks

Main implementation:

```text
pipeline/validate.py
```

### 8.1 Required Fields

- `COMP_NO`
- `REG_DT`
- `COMP_TYPE`
- `STATUS`
- `SOURCE`

The validator also checks the expected source columns and date parseability.

A blank `CLOSE_DT` is permitted for an open complaint. Missing `RESOLVED_DT` alone does not cause rejection.

### 8.2 Implemented Reason Codes

| Reason Code | Description |
|---|---|
| `MISSING_COMP_NO` | Complaint number missing |
| `MISSING_REG_DT` | Registration date missing |
| `INVALID_REG_DT` | Registration date invalid |
| `MISSING_COMP_TYPE` | Complaint category missing |
| `MISSING_STATUS` | Complaint status missing |
| `MISSING_SOURCE` | Complaint source missing |
| `INVALID_CLOSE_DT` | Closure date invalid |
| `INVALID_RESOLVED_DT` | Resolution date invalid |
| `CLOSE_BEFORE_REG` | Closure date precedes registration date |

These are implementation-level codes. The final controlled reason-code catalogue, severity and corrective actions still require business approval.

### 8.3 Warning Versus Rejection

The following rules require careful treatment:

- Missing `CLOSE_DT` alone is not a rejection.
- Missing `RESOLVED_DT` alone is not a rejection.
- Repeated `COMP_NO` values are flagged for investigation, not automatically deleted.
- Date-order semantics involving `RESOLVED_DT` remain unresolved.
- `CLOSE_BEFORE_REG` is currently a provisional rejection rule requiring business verification.

Warnings must not become rejections without an approved rule change.

## 9. Rejected-Record Persistence

Main implementation:

```text
pipeline/rejects.py
```

The implementation uses two DuckDB tables.

### 9.1 `rejected_records`

One row per rejected source record.

Stores:

- Reject ID.
- Source filename.
- Physical source row number.
- Validation run ID.
- Rejection timestamp.
- Non-PII source fields.

### 9.2 `rejection_reasons`

One row per reason associated with a rejected record.

Stores:

- Reject ID.
- Reason code.

This parent-child structure allows multiple rejection reasons for one source record without counting that record multiple times.

Consumer names and mobile numbers are excluded from rejected-record persistence.

## 10. Row Accounting

The ingestion process maintains the following mandatory equation:

```text
Rows Read = Rows Loaded + Rows Set Aside
```

For every file, the run log records:

- Run ID.
- Filename.
- File hash.
- Rows read.
- Rows loaded.
- Rows set aside.
- Accounting reconciliation status.
- Execution time.
- Ingestion status.
- Load timestamp.

A rejected record with three reason codes is still counted as one rejected source row.

## 11. DuckDB Tables

| Table | Purpose |
|---|---|
| `raw_complaints` | Valid complaint records |
| `rejected_records` | Rejected source-record information |
| `rejection_reasons` | Rejection reason codes |
| `ingestion_run_log` | Ingestion execution and accounting history |

These are the implemented ingestion and rejection tables. They are separate from the downstream analytical dimensional warehouse.

## 12. Analytical Warehouse Design

The overall project design calls for the following logical entities:

### 12.1 Complaint Fact Table

Stores complaint-level events and measures at a documented grain.

### 12.2 Category Dimension

Stores approved complaint-category descriptions and mappings.

### 12.3 Service-Area Dimension

Stores service-area and zone information, including a documented treatment for unallocated values.

### 12.4 Calendar Dimension

Stores date attributes for daily, weekly and monthly reporting.

### 12.5 Daily Complaint Summary

Supports daily complaint volumes and backlog analysis.

The exact physical schema, primary keys, foreign keys and SQL transformations must be verified against the warehouse workstream implementation before being described as deployed.

## 13. Service Performance Measures and KPIs

The project should maintain one central definition for every KPI.

| KPI | Definition |
|---|---|
| Registered Complaints | Eligible complaints registered during the reporting period |
| Resolved Complaints | Complaints resolved under the approved resolution definition |
| Open Complaints | Complaints considered open at the reporting cut-off |
| Median Resolution Time | Median resolution duration for the eligible population |
| P90 Resolution Time | 90th percentile resolution duration |
| SLA Compliance % | Percentage of eligible complaints meeting approved SLA targets |
| Daily Open Backlog | Open complaints at a defined reporting date |
| Backlog Age | Age of an open complaint at the reporting cut-off |
| Incident Measures | Measures based on an approved incident definition |

Final SLA calculations must not be published until the client confirms:

- SLA target definitions.
- Applicable complaint categories.
- SLA clock start and stop timestamps.
- Business calendar.
- Exclusion rules.
- Eligible complaint population.

Dashboard-specific KPI calculations should not differ from the central metric definitions.

## 14. Dashboard and Management Reporting

The dashboard workstream is intended to use Streamlit and Plotly.

### Dashboard Requirements

- Date filters.
- Complaint-category filters.
- Service-area filters.
- Ranked service-area performance table.
- Daily complaint trends.
- Resolution-time analysis.
- SLA performance views.
- Open-backlog trends.
- Backlog ageing.
- Weekly and monthly reporting.
- Incident analysis where source data supports it.

### Management Findings Report

The management report should:

- Answer the primary business question directly.
- Contain no more than six charts.
- Provide no more than three recommendations.
- Use evidence-based analysis.
- Explain assumptions and limitations.
- Avoid unsupported operational conclusions.

Dashboard and report completion must be verified against the integrated warehouse and actual outputs.

## 15. Actual Twelve-Month Data Verification

Recorded results from the local twelve-file KJSL batch test:

| Verification | Result |
|---|---:|
| Monthly files processed | 12 |
| Rows loaded | 31,293 |
| Final raw table rows | 31,293 |
| Duplicate complaint-ID groups | 881 |
| Extra records within duplicate groups | 882 |
| Conflicting duplicate groups | 102 |
| Duplicate groups without differences in audited fields | 779 |

### 15.1 Forward and Reverse Ingestion

Both forward and reverse ingestion runs loaded 31,293 rows.

When comparing business columns and excluding `loaded_at`, the difference was:

```text
Differing Rows = 0
```

The `loaded_at` timestamp naturally differs between separate executions.

### 15.2 Idempotency

On a repeat run:

- Months loaded: 0
- Months skipped: 12
- Rows loaded: 0
- Final raw rows: 31,293

This demonstrates repeat-load protection for the recorded test dataset.

### 15.3 Duplicate Complaint IDs

The audit identified 881 duplicate complaint-ID groups, containing 882 extra records.

Of these groups, 102 had differences in audited fields such as:

- Registration date.
- Status.
- Zone.
- Complaint category.

The implementation reports duplicates but does not automatically delete, merge or select a canonical record.

A client-approved duplicate-resolution policy is required.

These figures apply to the specific local dataset used in the recorded tests and should be revalidated against the exact dataset snapshot used for formal acceptance.

## 16. Testing and Quality Assurance

### Run the Complete Test Suite

```bash
python -m pytest -q
```

### Check Dependencies

```bash
python -m pip check
```

### Run Focused Tests

```bash
python -m pytest -q tests/test_validation.py
python -m pytest -q tests/test_ingest.py
python -m pytest -q tests/test_repeat_load.py
python -m pytest -q tests/test_batch_ingest.py
```

### Recorded Verification

For the `Raghu` batch-ingestion branch:

| Verification | Result |
|---|---|
| Python environment | Python 3.12.10 |
| Dependency check | No broken requirements |
| Full test suite | 26 passed |
| Forward batch ingestion | 31,293 rows |
| Reverse batch ingestion | 31,293 rows |
| Business-row comparison | Zero differences |
| Idempotency rerun | 12 files skipped |
| Final raw row count | 31,293 |

These results are branch-specific. The complete test suite must be executed again after integration on the final release commit.

## 17. Repository Structure

```text
CivicPulse-Phase1/
│
├── .github/
│   └── workflows/
│
├── dashboard/
│
├── data/
│   ├── raw/
│   ├── clean/
│   └── processed/
│
├── docs/
│   └── design.md
│
├── metrics/
│
├── notebooks/
│
├── pipeline/
│   ├── __init__.py
│   ├── batch_ingest.py
│   ├── ingest.py
│   ├── rejects.py
│   └── validate.py
│
├── sql/
│
├── tests/
│
├── Dockerfile
├── Makefile
├── pipeline.py
├── requirements.txt
└── .gitignore
```

Some directories represent planned workstream destinations. Their existence does not prove that every component is implemented or integrated.

## 18. Open Decisions and Risks

The following matters require client or team clarification:

1. Confirm the meaning and precedence of `REG_DT`, `RESOLVED_DT` and `CLOSE_DT`.
2. Confirm which timestamp stops the SLA clock.
3. Approve the final validation reason-code catalogue.
4. Verify whether `CLOSE_BEFORE_REG` is a valid rejection rule.
5. Approve canonical complaint-category mappings.
6. Approve canonical zone, status and source mappings.
7. Clarify treatment of `TANKER REQUEST`.
8. Clarify the handling of `TEST` and billing records.
9. Define duplicate complaint-ID resolution.
10. Investigate the structurally different September export.
11. Confirm rejected-record source-reference and privacy requirements.
12. Approve SLA targets, business calendar and exclusions.
13. Confirm the final dimensional warehouse schema.
14. Verify dashboard and reporting outputs against the integrated warehouse.

Until these decisions are approved, original values must be preserved. Dates, categories and duplicate IDs must not be silently changed.

## 19. Release Acceptance Checklist

- [ ] Raw client CSV files are excluded from Git.
- [ ] Local databases and generated data files are excluded from Git.
- [ ] Consumer names and phone numbers are not exposed in logs or reports.
- [ ] Twelve expected monthly files are identified.
- [ ] Every monthly file has a successful or safely skipped run-log outcome.
- [ ] Row accounting reconciles for every file.
- [ ] Rejected records retain source references and all applicable reason codes.
- [ ] Duplicate complaint IDs are reported without unapproved deduplication.
- [ ] Warehouse grain and schema are documented.
- [ ] KPI formulas and SLA semantics are approved.
- [ ] Dashboard outputs reconcile with warehouse queries.
- [ ] Management findings are evidence-based.
- [ ] Full automated tests pass on the integrated branch.
- [ ] Docker build and runtime are verified.
- [ ] CI passes on the release commit.
- [ ] Client and team approvals are recorded.

## 20. Final Project Status

This document consolidates the four CivicPulse Phase 1 workstreams into one technical reference.

### Verified Implementation Evidence

- Monthly ingestion.
- Data validation.
- Rejected-record persistence.
- Ingestion run logging.
- Row-accounting reconciliation.
- Twelve-month batch orchestration.
- Duplicate complaint-ID auditing.
- Forward/reverse ingestion comparison.
- Idempotent repeat-load testing.

### Still Requiring Integration or Approval

- Final business-rule approval.
- Controlled reason-code catalogue.
- Duplicate complaint-ID resolution policy.
- Final analytical warehouse implementation.
- Approved SLA calculations.
- Integrated dashboard and management report.
- Final client production acceptance.

**Document conclusion:** CivicPulse Phase 1 has a documented and tested ingestion, validation and data-quality foundation. The remaining warehouse, KPI, dashboard and business-approval work must be verified before the complete platform is declared production-ready.

---

**CivicPulse Phase 1 — Data Foundation and Service Analytics**  
**LogicVeda Technologies | Kshipra Jal Seva Limited | December 2026**
