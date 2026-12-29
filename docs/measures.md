# CivicPulse Phase 1 — KPI Measure Definitions

## Purpose
Centralized KPI calculations in metrics/measures.py.

## Five KPIs

1. **Complaint Volume:** Count distinct non-empty COMP_NO, excluding TEST category rows.
2. **Median Resolution Time:** Median duration from REG_DT to selected resolution endpoint, in hours.
3. **P90 Resolution Time:** 90th percentile of eligible resolution durations, in hours.
4. **Open Backlog:** Count distinct complaints with OPEN or IN PROGRESS status.
5. **SLA Compliance:** Percentage of eligible completed complaints resolved within category-specific allowed hours.

## Data Handling
- Exclude TEST category rows.
- Exclude empty complaint references.
- Normalize status values.
- Exclude invalid, missing and negative durations from duration calculations.
- Preserve duplicate source records; do not silently deduplicate.
- Do not modify input DataFrames.

## Pending Client Decisions
- Official resolution timestamp: CLOSE_DT or RESOLVED_DT.
- Category-wise SLA targets.
- 24x7 versus business-hours SLA clock.
- SLA denominator and missing-target treatment.
- Historical daily backlog methodology.
- Incident grouping and reporting conventions.

## Code and Tests
- Implementation: metrics/measures.py
- Tests: tests/test_measures.py
- KPI tests: python -m pytest -q tests/test_measures.py
- Full tests: python -m pytest -q
