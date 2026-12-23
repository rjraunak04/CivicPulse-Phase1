# Validation and Rejected Records Design

**Owner:** Data Validation Workstream
**Status:** Implementation draft — pending team review

## 1. Purpose

Validate complaint records and preserve rejected records for investigation.
Rejected records must not be silently dropped or corrected.

## 2. Scope

- Complaint validation using `pipeline/validate.py`.
- Rejected-record persistence using `pipeline/rejects.py`.
- Rejection reason codes.
- Source-file and source-row traceability.
- Row-accounting verification.
- Automated tests.

Monthly file ingestion and warehouse loading remain separate workstreams.

## 3. Rejected-record storage

DuckDB contains two tables:

### rejected_records

Stores one record per rejected source row, including reject ID, source file,
source row number, validation run ID, rejection timestamp and selected
non-personal complaint fields.

`CONSUMER` and `MOBILE` are excluded.

### rejection_reasons

Stores the reason codes associated with each rejected record.
A rejected record can have multiple reason codes.

## 4. Source-row traceability

Source row numbers are 1-based physical CSV line numbers, including the
header. The first data row is line 2.

The caller supplies source row numbers to `persist_rejections()`.

## 5. Current rejection reason codes

- `MISSING_COMP_NO`
- `MISSING_REG_DT`
- `INVALID_REG_DT`
- `MISSING_COMP_TYPE`
- `MISSING_STATUS`
- `MISSING_SOURCE`
- `INVALID_CLOSE_DT`
- `INVALID_RESOLVED_DT`
- `CLOSE_BEFORE_REG`

`CLOSE_BEFORE_REG` remains provisional and requires business-rule confirmation.

## 6. Row accounting

Rows Read = Rows Loaded + Rows Rejected

The `reconcile_row_counts()` helper checks this equation.
Loaded-row counts must be supplied by the caller.

## 7. Duplicate protection

A uniqueness constraint involving source file, source row number and
validation run ID blocks duplicate persistence for the same run.

## 8. Privacy

The original raw CSV is not modified. The rejects table excludes consumer
names and mobile numbers. Source filename and row number locate the original
record in the raw file.

The team must confirm that this reference-based approach satisfies the
client's investigation requirement.

## 9. Verification

Current verification:

- 32 automated tests passing.
- March 2026 file: 2,050 rows read.
- 2,019 provisionally valid rows.
- 31 provisionally rejected rows.
- All 31 rejected rows persisted in DuckDB.
- Duplicate persistence blocked.
- Accounting reconciled: 2,050 = 2,019 + 31.

## 10. Pending decisions

- Confirm provisional rejection rules, especially `CLOSE_BEFORE_REG`.
- Confirm source-reference approach for rejected-record investigation.
- Agree on loader interface and validation run ID generation.
- Integrate loaded-row counts for end-to-end per-file accounting.
- Finalize reason-code catalogue and warning classification.

This document describes the current implementation, not approved final
business rules.