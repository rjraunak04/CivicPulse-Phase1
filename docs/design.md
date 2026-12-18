# CivicPulse Phase 1 — Unified Project Design

**Project:** Service Analytics Platform for Kshipra Jal Seva Limited (KJSL)  
**Organisation:** LogicVeda Technologies  
**Release:** Phase 1 — v1.0.0  
**Reporting period:** November 2025–October 2026  
**Document status:** Consolidated technical design; implementation and approval boundaries are stated explicitly.

---

## 1. Executive overview

CivicPulse Phase 1 establishes a trustworthy data foundation for analysing KJSL customer complaints and service operations. The project brings together four workstreams:

1. **Loader / ingestion:** discover and load the twelve monthly complaint exports into DuckDB.
2. **Checks / data quality:** validate source structure and records, retain rejected records with reason codes, and reconcile row counts.
3. **Warehouse / measures:** define the analytical data model and consistent service-performance measures.
4. **Dashboard / report:** present operational trends and evidence-based findings to business users.

The central business question is:

> Which service areas frequently miss repair targets, and how does operational performance change across the twelve-month reporting period?

The project must preserve source data, make every row's processing outcome auditable, prevent repeat ingestion, protect personal information, and clearly distinguish measured facts from unresolved business assumptions.

## 2. Business goals, scope and exclusions

### 2.1 Goals

- Reproducibly ingest the twelve monthly complaint exports.
- Validate complaint records and preserve rejected-row references and reasons.
- Maintain file-level row accounting and ingestion audit history.
- Establish a dimensional analytical model for complaints, service areas, categories and dates.
- Define service-level, resolution-time, backlog and incident measures consistently.
- Provide an interactive dashboard and a concise management findings report.

### 2.2 Phase 1 scope

**In scope**
- Monthly KJSL complaint exports from November 2025 through October 2026.
- Structural and row-level data quality checks.
- Duplicate-file prevention and duplicate complaint-ID profiling.
- Rejected-record persistence and reason-code reporting.
- Analytical warehouse design, KPI definitions and operational analysis.
- Dashboard and management reporting design.

**Out of scope**
- Predictive forecasting (planned for a later release).
- Editing or correcting the original complaint register.
- Network-infrastructure analysis where the required infrastructure data is unavailable.
- Billing disputes in complaint-service performance measures.

## 3. Team workstreams and ownership

| Team member | Workstream | Main responsibility |
|---|---|---|
| Athanti Jaswanth | Loader — Data Loading | Monthly source-file ingestion and load orchestration |
| Ankur Kumar Jaiswal | Checks — Data Validation | Validation rules, warnings/rejections, reason codes, reject retention and data-quality evidence |
| Thummanapally Shivani | Warehouse — Data Storage, Measures and KPIs | Analytical data organisation, metric definitions and warehouse outputs |
| Raghunath Kamlekar | Dashboard and Report — Data Visualization | Streamlit dashboard, visual analysis and management findings |

Workstream ownership does not mean that every downstream component is production-complete. The status section below separates code verified in the available branches from design/planned components.

## 4. End-to-end architecture

```text
12 monthly KJSL complaint CSV files
                |
                v
      File discovery and checks
                |
                v
       Monthly ingestion runner
                |
                v
       Source structure checks
                |
                v
       Row-level validation
          /           \
         /             \
        v               v
   Valid records    Rejected records
        |               |
        v               v
 DuckDB raw table   Reject tables + reason codes
        \               /
         \             /
          v           v
      Ingestion run log and row reconciliation
                     |
                     v
       Analytical warehouse / dimensional model
                     |
                     v
        Central KPI and service-measure layer
                     |
                     v
       Streamlit dashboard and management report
```

The architecture is a logical end-to-end design. The ingestion, validation and rejection persistence path is implemented in the available code. Warehouse, KPI and dashboard components are workstreams in the overall project; do not treat the diagram alone as proof that those components are integrated or production-ready.

## 5. Technology stack

| Layer | Technology / approach |
|---|---|
| Language | Python 3.11+ |
| Tabular processing | Pandas |
| Analytical database | DuckDB |
| File format / analytical storage | CSV source files; Parquet planned for analytical outputs |
| Validation | Project validation module in `pipeline/validate.py` |
| Dashboard | Streamlit |
| Charts | Plotly |
| Tests | Pytest |
| CI | GitHub Actions |
| Container | Docker |
| SQL | DuckDB SQL |

The actual developer environment used for the verified ingestion work was Python 3.12.10. The project baseline allows Python 3.11 or later.

## 6. Source data contract and privacy

### 6.1 Expected complaint columns

`COMP_NO, REG_DT, CLOSE_DT, COMP_TYPE, ZONE, STATUS, SOURCE, CONSUMER, MOBILE, LOCALITY, RESOLVED_DT`

The ingestion implementation reads source fields as strings to preserve original representations, including date text and leading zeroes. The raw table retains the source fields for authorised internal processing.

### 6.2 Data handling rules

- Do not modify source CSV files in place.
- Do not silently rename, drop, synthesize or correct source values.
- Keep raw client files and local DuckDB/Parquet outputs out of Git.
- Do not expose `CONSUMER` or `MOBILE` in logs, reports, screenshots, examples or version control.
- Rejected-record persistence excludes `CONSUMER` and `MOBILE`; the source filename and physical source-row number provide a reference to the unchanged raw file.
- Access to local raw source files must remain restricted.

The repository's `.gitignore` protects local raw/processed data and database artifacts. Confirm the current ignore rules before adding any new data location or generated artifact.

## 7. Ingestion and batch orchestration

### 7.1 Monthly ingestion

The monthly ingestion module is `pipeline/ingest.py`. Its responsibilities include:

1. Read one monthly CSV while preserving source values.
2. Compute a SHA-256 file hash.
3. Check the run log for an already-loaded filename or content hash.
4. Validate records using the authoritative `validate_complaints` function.
5. Insert valid rows into `raw_complaints`.
6. Persist rejected rows and their reason codes.
7. Record run metadata and row counts in `ingestion_run_log`.
8. Commit valid rows, rejected rows, reasons and run log in a DuckDB transaction.

A previously loaded file is returned as `SKIPPED_DUPLICATE` unless force reload is requested. Force reload replaces the previous rows and reject information for that source filename within the ingestion transaction.

### 7.2 Twelve-month batch runner

The batch orchestrator is `pipeline/batch_ingest.py`.

- Requires exactly twelve CSV files in the input directory.
- Discovers and sorts files deterministically.
- Supports forward and reverse filename order.
- Calls the same monthly ingestion function for each file.
- Accepts only `LOADED` and `SKIPPED_DUPLICATE` outcomes.
- Checks that twelve distinct files have successful run-log entries.
- Audits repeated complaint identifiers without deleting records.

### 7.3 Command-line usage

Load one month:

```bash
python pipeline.py --file data/raw/KJSL_complaints_2025_11.csv
```

Options for the monthly command:
- `--db <path>`: DuckDB destination; default `data/processed/civicpulse.duckdb`.
- `--force`: replace the prior load for the same source filename.

Load all twelve months:

```bash
python -m pipeline.batch_ingest --input-dir data/raw --db data/processed/civicpulse.duckdb
```

Run in reverse order for order-independence testing:

```bash
python -m pipeline.batch_ingest --input-dir data/raw --db data/processed/civicpulse_reverse.duckdb --reverse
```

The input directory must contain exactly the twelve monthly complaint CSVs; do not place the separate targets file in that directory unless the batch contract is intentionally changed.

## 8. Validation, warnings and rejected records

### 8.1 Required fields and checks

The current validator requires:
- `COMP_NO`
- `REG_DT`
- `COMP_TYPE`
- `STATUS`
- `SOURCE`

It also checks that expected source columns exist and validates nonblank `REG_DT`, `CLOSE_DT` and `RESOLVED_DT` values for parseability. A blank `CLOSE_DT` is permitted for an open complaint. A missing `RESOLVED_DT` does not independently cause rejection.

Current implementation reason codes include:

| Reason code | Meaning |
|---|---|
| `MISSING_COMP_NO` | Complaint number missing |
| `MISSING_REG_DT` | Registration date missing |
| `INVALID_REG_DT` | Registration date cannot be parsed |
| `MISSING_COMP_TYPE` | Complaint category missing |
| `MISSING_STATUS` | Status missing |
| `MISSING_SOURCE` | Source missing |
| `INVALID_CLOSE_DT` | Nonblank closure date cannot be parsed |
| `INVALID_RESOLVED_DT` | Nonblank resolution date cannot be parsed |
| `CLOSE_BEFORE_REG` | Closure date precedes registration date |

These are implementation-level codes, not a client-approved controlled catalogue. Final severity, corrective action and reject-versus-warning treatment require business approval.

### 8.2 Warning versus rejection

A warning must not become a rejection unless an approved rule explicitly changes its treatment. In particular:
- Missing `CLOSE_DT` alone is not a rejection.
- Missing `RESOLVED_DT` alone is not a rejection.
- Repeated `COMP_NO` values are flagged for investigation; they are not automatically deleted or rejected by the duplicate-ID audit.
- Date-order semantics involving `RESOLVED_DT` remain unresolved.
- `CLOSE_BEFORE_REG` is implemented as a provisional rejection candidate and requires business verification.

### 8.3 Reject persistence

The implementation uses two DuckDB tables:

**`rejected_records` — one row per rejected source record**
- Unique reject identifier.
- Source filename.
- Physical CSV row number (header is line 1; first data row is line 2).
- Validation run identifier and rejection timestamp.
- Non-PII source fields.

**`rejection_reasons` — one row per reason attached to a rejected record**
- Reject identifier.
- Reason code.

This parent/child design supports multiple reason codes per rejected row without counting the same source record multiple times in row accounting.

## 9. Row accounting and auditability

For each source file, the ingestion run log stores:
- Run ID, filename and SHA-256 hash.
- Rows read, rows loaded and rows set aside.
- Whether accounting reconciled.
- Run status, execution time and load timestamp.

Mandatory equation:

```text
rows_read = rows_loaded + rows_set_aside
```

A rejected record with multiple reason codes is counted once as a rejected source row. Reason-code occurrence counts may therefore exceed the number of rejected records.

## 10. DuckDB ingestion tables

| Table | Grain | Purpose |
|---|---|---|
| `raw_complaints` | One accepted source row | Stores valid complaint source fields plus source filename, source row number and load timestamp |
| `rejected_records` | One rejected source row | Retains non-PII rejected-row details and source reference |
| `rejection_reasons` | One reject/reason pair | Stores all applicable reason codes |
| `ingestion_run_log` | One ingestion attempt | Stores file identity, counts, status, reconciliation and runtime |

These are the implemented ingestion/rejection tables. They should not be confused with the downstream dimensional warehouse model.

## 11. Analytical warehouse and service measures

The overall project design calls for a dimensional model with the following logical entities:

- **Complaint fact:** complaint-level events and measures at an explicitly documented grain.
- **Category dimension:** approved complaint-category descriptions and mappings.
- **Service-area dimension:** approved zone/service-area labels, including a documented treatment for unallocated values.
- **Calendar dimension:** date attributes used for daily, weekly and monthly reporting.
- **Daily summary:** daily complaint volumes and backlog snapshots/aggregates.

The exact physical schema, keys, slowly changing dimension policy and SQL transformation implementation must be confirmed against the warehouse workstream deliverables before describing them as deployed.

### 11.1 KPI catalogue to define centrally

| KPI | Required definition / caution |
|---|---|
| Registered complaints | Count of eligible complaint records by registration date |
| Resolved complaints | Count under an approved resolution-date/status definition |
| Open complaints | Complaints considered open at the reporting cut-off |
| Resolution time | Difference between the approved start and stop timestamps |
| Median resolution time | Median over the explicitly defined eligible population |
| P90 resolution time | 90th percentile over the same documented population |
| SLA compliance % | Numerator and denominator must follow approved SLA rules and targets |
| Open backlog | Open complaints as of a defined date/time |
| Backlog age | Cut-off timestamp minus the approved age-start timestamp |
| Incident measures | Must define how multiple complaints map to one service incident |

Do not calculate or publish final SLA performance until the client confirms the SLA target file, applicable complaint categories, clock start/stop fields, business calendar and exclusion rules. A KPI must have one shared definition and central calculation rather than separate dashboard-specific formulas.

## 12. Dashboard and management report

The dashboard workstream is intended to use Streamlit and Plotly. The designed user experience includes:
- Date, category and service-area filters.
- Ranked service-area performance table.
- Daily complaint trend.
- Resolution-time and SLA views.
- Open-backlog trend and ageing.
- Weekly complaint status and monthly reporting views.
- Incident analysis where the source supports a defensible incident definition.

The management report should answer the business question directly, use no more than six charts and no more than three recommendations, and state assumptions and limitations. Recommendations must be supported by analysed results, not inferred from design requirements.

**Implementation note:** dashboard and report features are part of the assigned project workstream, but this consolidated document does not claim their completion or integration without verified source files and execution evidence.

## 13. Actual data verification recorded for the twelve-month batch

The following results were recorded from the local twelve-file KJSL run:

| Check | Recorded result |
|---|---:|
| Monthly files processed | 12 |
| Rows loaded | 31,293 |
| Final `raw_complaints` rows | 31,293 |
| Duplicate complaint-ID groups | 881 |
| Extra records within duplicate groups | 882 |
| Duplicate groups with differences in audited fields | 102 |
| Duplicate groups with no differences in audited fields | 779 |

Forward and reverse batch runs each loaded 31,293 rows. Comparing business columns while excluding `loaded_at` produced zero differing rows. The timestamp naturally differs between separate executions.

An idempotency rerun skipped all twelve already-loaded files, loaded zero additional rows and preserved the final raw row count at 31,293.

### 13.1 Duplicate-ID interpretation

The duplicate audit compares registration date, status, zone and complaint category for repeated complaint IDs. It reports duplicates and conflicting groups; it does not resolve them.

No duplicate records were automatically deleted, collapsed or selected as canonical. The 102 conflicting groups require a client-approved resolution policy and clarification of whether repeated complaint IDs represent repeated channel submissions, corrections or distinct events.

These batch figures are specific to the recorded local test dataset and should be rechecked against the exact data snapshot used for any formal client acceptance.

## 14. Testing and quality gates

Run the complete automated test suite:

```bash
python -m pytest -q
```

Check dependency consistency:

```bash
python -m pip check
```

Useful focused tests include:

```bash
python -m pytest -q tests/test_validation.py
python -m pytest -q tests/test_ingest.py
python -m pytest -q tests/test_repeat_load.py
python -m pytest -q tests/test_batch_ingest.py
```

Recorded verification for the `Raghu` batch-ingestion branch:
- `python -m pip check`: no broken requirements.
- Full test suite: **26 passed**.
- Actual twelve-month forward and reverse batch runs: 31,293 rows each.
- Business-row comparison excluding `loaded_at`: zero differences.
- Idempotency rerun: twelve files skipped and no additional rows loaded.

Do not transfer these results automatically to another branch or to the final integrated repository state. Re-run the suite after branch integration and record the exact commit SHA and command output.

## 15. Repository layout

The project repository is organised around these responsibilities:

```text
CivicPulse-Phase1/
├── .github/workflows/       # CI automation
├── dashboard/               # Streamlit application workstream
├── data/                    # Local-only source and processed data
├── docs/                    # Design, specifications and project notes
├── metrics/                 # Shared KPI definitions/calculations
├── notebooks/               # Exploratory analysis
├── pipeline/
│   ├── batch_ingest.py      # Twelve-month orchestration
│   ├── ingest.py            # Monthly ingestion and run log
│   ├── rejects.py           # Reject persistence and row accounting
│   └── validate.py          # Authoritative row validator
├── sql/                     # Warehouse SQL/transforms
├── tests/                   # Automated tests
├── pipeline.py              # Monthly ingestion CLI
├── requirements.txt
├── Dockerfile
└── README.md
```

Some folders represent workstream destinations and may contain additional files as the warehouse, metrics and dashboard are integrated. Consult the actual branch tree rather than assuming every illustrative path exists.

## 16. Open decisions and risks

The following items require explicit client or team decisions:

1. Confirm the business meaning and precedence of `REG_DT`, `RESOLVED_DT` and `CLOSE_DT`; in particular, which timestamp stops the SLA clock.
2. Approve the final validation reason-code catalogue, severity and corrective action.
3. Confirm whether `CLOSE_BEFORE_REG` is a true rejection rule.
4. Approve canonical complaint-category, zone, status and source mappings.
5. Clarify treatment of `TANKER REQUEST`, `TEST` and billing records.
6. Define duplicate complaint-ID resolution and audit policy.
7. Investigate the structurally different September export.
8. Confirm that source filename plus physical row number and restricted raw-file access meet rejected-record investigation needs.
9. Approve SLA targets, business calendar, denominator and exclusions.
10. Confirm the dimensional warehouse schema and KPI grain.
11. Verify dashboard/report outputs against the integrated warehouse.
12. Re-run tests, Docker build and CI on the final integrated commit.

Until decisions are approved, retain original values and report uncertainty. Do not silently normalize categories, adjust dates, remove duplicate IDs or infer SLA semantics.

## 17. Security, reproducibility and release checklist

Before a release is accepted:

- [ ] Raw client CSV files and local databases are excluded from Git.
- [ ] No consumer names or phone numbers appear in logs, reports, screenshots or committed files.
- [ ] Exactly twelve expected monthly source files are identified and their identities recorded.
- [ ] Every file has a successful or safely skipped run-log outcome.
- [ ] Row accounting reconciles for every loaded file.
- [ ] Rejected rows retain source references and all applicable reason codes.
- [ ] Duplicate complaint IDs are reported; no unapproved deduplication is applied.
- [ ] Warehouse grain, keys and transformations are documented.
- [ ] KPI formulas and SLA semantics are approved and centralised.
- [ ] Dashboard filters and outputs reconcile to warehouse queries.
- [ ] Management findings are evidence-based and disclose limitations.
- [ ] Full tests and CI pass on the exact release commit.
- [ ] Docker build and runtime are verified on the integrated branch.
- [ ] Client/team approval is recorded for pending business rules.

## 18. Document and implementation status

This document consolidates the project purpose, four team workstreams, implemented ingestion/validation path, data-quality evidence, target warehouse/KPI design and dashboard/report requirements.

**Verified in the available implementation evidence:** monthly ingestion, validation, reject persistence, run logging, row accounting, twelve-month orchestration, duplicate-ID audit, forward/reverse order comparison and idempotent rerun testing.

**Not asserted as production-complete by this document:** approved business rules, final reason-code catalogue, duplicate resolution, final dimensional warehouse implementation, approved SLA calculations, integrated dashboard/report and client production acceptance.

The document is a unified technical reference, not a substitute for review/approval of unresolved client rules or for integrating and testing the separate workstream branches.
