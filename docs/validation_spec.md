# KJSL Data Validation Specification

**Project:** CivicPulse – Phase 1  
**Module:** Data Foundation and Service Analytics  
**Version:** Draft 0.1  
**Date:** 13 December 2026  
**Owner:** Data Validation Workstream

## 1. Objective

Define a reproducible validation process for the 12 monthly KJSL complaint exports. The process must identify structural, value-level and logical data-quality issues while preserving source data and maintaining complete row-level accountability.

## 2. Dataset profile

| Metric | Observed value |
|---|---:|
| Monthly files | 12 |
| Complaint rows | 31,845 |
| Columns per monthly file | 11 |
| Target categories | 6 |
| Missing CLOSE_DT | 3,145 |
| Missing ZONE | 1,269 |
| Missing RESOLVED_DT | 12,728 |
| Rows involved in repeated COMP_NO values | 1,799 |
| Distinct repeated COMP_NO values | 899 |
| Distinct COMP_TYPE representations | 21 |
| Distinct STATUS representations | 8 |

All monthly files currently have the same observed column structure:

`COMP_NO, REG_DT, CLOSE_DT, COMP_TYPE, ZONE, STATUS, SOURCE, CONSUMER, MOBILE, LOCALITY, RESOLVED_DT`

The targets file has three columns: `COMP_TYPE`, `TIME_ALLOWED_HRS`, `CLOCK`.

## 3. BRD requirements

### R4 — Row validation

Every row must be checked for:
- Expected structure and required fields.
- Valid values, including known complaint categories and zones.
- Logical consistency, including closure not preceding registration.

### R5 — Reject handling

- Failed rows must be set aside with a reason code.
- Rows must not be silently dropped or silently corrected.
- Original source data must remain unchanged.

### R6 — Row accounting

For every input file:

**Rows read = Rows loaded + Rows set aside**

Any additional treatment, such as exclusions from business measures, must be separately accounted for and documented.

### R7 — Monthly data-quality note

Produce a monthly note containing:
- Counts by reason code.
- Representative examples that do not expose consumer personal information.

## 4. Proposed validation layers

| Layer | Checks |
|---|---|
| Structural | Required columns, unexpected columns, readable file |
| Required fields | Missing complaint number, registration date, category, status |
| Value checks | Known categories, zones, statuses and sources |
| Date checks | Parseable dates and logical date relationships |
| Duplicate checks | Repeated complaint numbers flagged for investigation |
| Accounting | Read, loaded and set-aside counts reconcile |

## 5. Observed issues and proposed treatment

| Observed issue | Proposed treatment | Approval status |
|---|---|---|
| Repeated COMP_NO | Flag for duplicate investigation; do not automatically reject | Pending |
| Missing ZONE | Assign to Unallocated for reporting, as specified in BRD | BRD requirement |
| Missing CLOSE_DT | Evaluate in relation to complaint status | Pending |
| Missing RESOLVED_DT | Evaluate according to approved resolution/closure rules | Pending |
| Category spelling variations | Use an explicit, documented canonical mapping | Pending |
| Mixed-case STATUS values | Propose case normalization; flag unknown values | Pending |
| BILLING records | Exclude from complaint measures as specified in BRD | BRD requirement |
| TEST records | Do not count as complaints; record their treatment separately | BRD requirement |
| TANKER REQUEST | Seek client clarification | Open question |

## 6. Important date and business-rule constraints

- Registration date must be parseable.
- A closure date earlier than registration is a logical inconsistency.
- Blank closure dates may be valid for open complaints.
- `RESOLVED_DT` and `CLOSE_DT` must not be treated as interchangeable without an approved business rule.
- Multiple source date formats and the reported month-shift issue require investigation before date correction.
- No raw source file should be modified.

## 7. Rejection reason codes

A controlled reason-code catalogue must be agreed before production use.

Potential reason-code groups include:
- Missing required identifier.
- Invalid registration date.
- Unparseable date.
- Invalid category.
- Invalid status.
- Logical date inconsistency.
- Invalid source value.

These are proposed groups, not approved KJSL reason-code values. The final catalogue must define code, description, severity and handling rule.

## 8. Pending client/team decisions

1. Which timestamp determines the SLA clock stop: `RESOLVED_DT` or `CLOSE_DT`?
2. What is the approved handling of multiple date formats and the month-shifted records?
3. What is the canonical category mapping?
4. What is the canonical zone mapping?
5. What should happen to `TANKER REQUEST` records?
6. How should duplicate complaints logged through multiple channels be represented?
7. How should the differently structured September export be handled?

## 9. Acceptance criteria

- Every monthly file is structurally checked.
- Every row receives a documented processing outcome.
- Failed rows are retained separately with reason codes.
- No silent dropping or correction occurs.
- Row accounting reconciles for every file.
- Monthly quality notes report counts by reason code.
- Personal information is excluded from logs, screenshots, reports and version control.
- Raw client files remain unchanged and excluded from Git.

## 10. Implementation boundary

The validation workstream will own the validation engine and its tests. Loader and warehouse interfaces will be coordinated with the respective teammates before integration.

**Document status:** Draft for team review. Pending business-rule and reason-code approval.
