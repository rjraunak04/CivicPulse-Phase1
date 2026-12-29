# CivicPulse Phase 1 — Dashboard Review Figures & Reproducing Queries

**Dataset Scope:** All 12 monthly files (November 2025 – October 2026) loaded into `data/processed/civicpulse.duckdb` (`31,293` rows passing checks in `raw_complaints`; `27,156` active rows excluding `TEST`, `TANKER REQUEST`, and `BILLING`).  
**Dashboard Entry Point:** `app.py` / `dashboard/app.py` (default filters: full date range, all non-excluded complaint categories and zones).  
**Stored Queries File:** [sql/review_figures.sql](../sql/review_figures.sql)

## Recorded Review Figures (Under Client-Agreed Definitions)

| # | Measure | Exact Dashboard Display | Query Output | Reproducing Query |
|---:|---|---|---:|---|
| 1 | Registered Complaints | `26,479` | `26479` | Query 1 in [sql/review_figures.sql](../sql/review_figures.sql) |
| 2 | Open Backlog | `2,652` | `2652` | Query 2 in [sql/review_figures.sql](../sql/review_figures.sql) |
| 3 | Median Resolution | `40.0 hrs` | `40.0` | Query 3 in [sql/review_figures.sql](../sql/review_figures.sql) |

> **Client-Agreed Calculation Notes:** Per Rekha Chouhan's written confirmation ([docs/measures.md](measures.md)), `TEST`, `TANKER REQUEST`, and `BILLING` rows are excluded from complaint measures and only rows passing checks (`raw_complaints`) are counted. Resolution duration uses `REG_DT` to `RESOLVED_DT` from April 2026 onward, and `CLOSE_DT` minus 3 days for November 2025 – March 2026 where `RESOLVED_DT` does not exist.

## How to Run Each Stored Query

Run all three queries from [sql/review_figures.sql](../sql/review_figures.sql) against `data/processed/civicpulse.duckdb` in PowerShell:

```powershell
.venv\Scripts\python.exe -c "import duckdb, pathlib
sql_text = pathlib.Path('sql/review_figures.sql').read_text(encoding='utf-8')
queries = [q.strip() for q in sql_text.split(';') if q.strip()]
with duckdb.connect('data/processed/civicpulse.duckdb', read_only=True) as conn:
    for idx, query in enumerate(queries, start=1):
        print(f'Query {idx}:', conn.execute(query).fetchone()[0])
"
```

Expected output:

```text
Query 1: 26479
Query 2: 2652
Query 3: 40.0
```
