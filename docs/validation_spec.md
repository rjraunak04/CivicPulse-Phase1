# KJSL Data Validation Specification

**Project:** CivicPulse – Phase 1
**Module:** Data Foundation and Service Analytics
**Version:** Draft 0.2
**Date:** 14 December 2026
**Owner:** Data Validation Workstream

## 1. Objective

Define a reproducible validation process for the 12 monthly KJSL complaint exports. The process must identify structural, value-level and logical data-quality issues while preserving source data and maintaining complete row-level accountability.

The validation process must:

- Identify invalid and incomplete records.
- Retain rejected records with explicit reason codes.
- Preserve original source data without silent corrections.
- Maintain row-level accounting for every input file.
- Produce monthly data-quality summaries.
- Separate technical validation from business-rule-dependent decisions.

## 2. Dataset Profile

The validation workstream received 12 monthly complaint files covering November 2025 to October 2026 and one complaint-target reference file.

| Metric | Observed value |
|---|---:|
| Monthly complaint files | 12 |
| Total complaint rows | 31,845 |
| Columns per monthly file | 11 |
| Target categories | 6 |
| Missing CLOSE_DT | 3,145 |
| Missing ZONE | 1,269 |
| Missing RESOLVED_DT | 12,728 |
| Rows involved in repeated COMP_NO values | 1,799 |
| Distinct repeated COMP_NO values | 899 |
| Distinct COMP_TYPE representations | 21 |
| Distinct STATUS representations | 8 |

All monthly files have the following observed column structure:

`COMP_NO, REG_DT, CLOSE_DT, COMP_TYPE, ZONE, STATUS, SOURCE, CONSUMER, MOBILE, LOCALITY, RESOLVED_DT`

The targets file has three columns:

`COMP_TYPE, TIME_ALLOWED_HRS, CLOCK`

### 2.1 Monthly row counts

| Month | Rows |
|---|---:|
| November 2025 | 2,101 |
| December 2025 | 2,034 |
| January 2026 | 2,253 |
| February 2026 | 2,201 |
| March 2026 | 2,050 |
| April 2026 | 2,506 |
| May 2026 | 2,895 |
| June 2026 | 2,903 |
| July 2026 | 3,407 |
| August 2026 | 3,699 |
| September 2026 | 3,484 |
| October 2026 | 2,312 |
| **Total** | **31,845** |

## 3. BRD Requirements

### R4 — Row Validation

Every row must be checked for:

- Expected structure and required fields.
- Valid values, including known complaint categories and zones.
- Logical consistency, including closure not preceding registration.
- Parseable date values.
- Other approved business validation rules.

### R5 — Reject Handling

- Failed rows must be set aside with a reason code.
- Rows must not be silently dropped or silently corrected.
- Original source data must remain unchanged.
- Rejected records must remain available for investigation and reporting.

### R6 — Row Accounting

For every input file:

**Rows read = Rows loaded + Rows set aside**

Any additional treatment, such as exclusions from business measures, must be separately accounted for and documented.

### R7 — Monthly Data-Quality Note

Produce a monthly note containing:

- Counts by reason code.
- Representative examples that do not expose consumer personal information.
- Relevant data-quality observations.
- Reconciliation of input and output records.

## 4. Proposed Validation Layers

| Layer | Checks |
|---|---|
| Structural | Required columns, unexpected columns, readable file |
| Required fields | Missing complaint number, registration date, category, status and source |
| Value checks | Known categories, zones, statuses and sources |
| Date checks | Parseable dates and logical date relationships |
| Duplicate checks | Repeated complaint numbers flagged for investigation |
| Accounting | Read, loaded and set-aside counts reconcile |
| Reporting | Monthly reason-code counts and quality observations |

## 5. Observed Issues and Proposed Treatment

| Observed issue | Proposed treatment | Approval status |
|---|---|---|
| Repeated COMP_NO | Flag for duplicate investigation; do not automatically reject | Pending |
| Missing ZONE | Assign to Unallocated for reporting, as specified in BRD | BRD requirement |
| Missing CLOSE_DT | Evaluate in relation to complaint status | Pending |
| Missing RESOLVED_DT | Do not automatically reject; evaluate according to approved resolution/closure rules | Pending |
| Category spelling variations | Use an explicit, documented canonical mapping | Pending |
| Mixed-case STATUS values | Propose case normalization; flag unknown values | Pending |
| BILLING records | Exclude from complaint measures as specified in BRD | BRD requirement |
| TEST records | Do not count as complaints; record their treatment separately | BRD requirement |
| TANKER REQUEST | Seek client clarification | Open question |
| Invalid date relationships | Retain with reason code or warning according to approved rule | Pending |

## 6. Important Date and Business-Rule Constraints

- Registration date must be parseable.
- A closure date earlier than registration is a logical inconsistency and is currently treated as a provisional rejection condition.
- Blank closure dates may be valid for open complaints.
- Missing `RESOLVED_DT` must not independently cause rejection.
- `RESOLVED_DT` and `CLOSE_DT` must not be treated as interchangeable without an approved business rule.
- Mixed date formats must be parsed consistently.
- The reported month-shift issue requires investigation before any date correction.
- No raw source file should be modified.
- Date-related business rules must be reviewed before production approval.

### 6.1 Actual Validation and Date Profiling Findings

The initial validation engine was executed against all 12 monthly complaint files containing 31,845 records.

**Initial validation baseline**

| Metric | Observed value |
|---|---:|
| Rows read | 31,845 |
| Rows provisionally valid | 31,293 |
| Rows provisionally rejected | 552 |
| Accounting reconciliation | Passed |

All 12 monthly files reconciled individually.

The initial implementation assigned all 552 provisionally rejected records the reason code `CLOSE_BEFORE_REG`.

**RESOLVED_DT profiling**

| Metric | Observed value |
|---|---:|
| Total complaint records | 31,845 |
| Successfully parsed RESOLVED_DT | 19,117 |
| Missing RESOLVED_DT | 12,728 |
| Invalid nonblank RESOLVED_DT | 0 |

The observed data showed that `RESOLVED_DT` was missing throughout November 2025 to March 2026 and populated in the subsequent monthly files.

**Timestamp relationship findings**

| Relationship | Records |
|---|---:|
| RESOLVED_DT earlier than REG_DT | 16,183 |
| CLOSE_DT earlier than RESOLVED_DT | 352 |
| CLOSE_DT later than RESOLVED_DT | 18,765 |
| Comparable CLOSE_DT and RESOLVED_DT records | 19,117 |

The median difference between registration and resolution timestamps, among records where resolution preceded registration, was approximately 2.5 days across April to October 2026.

The median difference between closure and resolution timestamps was 3 days.

**Interpretation**

These findings indicate systematic timestamp-ordering differences that require clarification of source-system semantics and business event definitions.

They do not establish that the timestamps are incorrectly recorded. The fields may represent different operational events.

Therefore:

- `RESOLVED_DT` earlier than `REG_DT` must remain a data-quality warning pending clarification.
- `RESOLVED_DT` later than `CLOSE_DT` must remain a data-quality warning pending clarification.
- Missing `RESOLVED_DT` must not independently cause rejection.
- The `CLOSE_BEFORE_REG` rule remains provisional and requires source-data and business-rule verification.
- No timestamp must be silently corrected or substituted.

These findings are based on the observed dataset and are not evidence of approved business semantics.

## 7. Rejection Reason Codes

A controlled reason-code catalogue must be agreed before production use.

Potential reason-code groups include:

- Missing required identifier.
- Missing required registration date.
- Invalid registration date.
- Unparseable date.
- Missing required complaint category.
- Missing required status.
- Missing required source.
- Invalid closure date.
- Logical date inconsistency.
- Invalid category.
- Invalid status.
- Invalid source value.

These are proposed groups, not approved KJSL reason-code values.

The final catalogue must define:

- Reason code.
- Description.
- Severity.
- Applicable validation rule.
- Reject or warning treatment.
- Required corrective action.
- Approval status.

Warnings and rejections must be distinguishable in the validation output.

## 8. Pending Client and Team Decisions

1. Which timestamp determines the SLA clock stop: `RESOLVED_DT` or `CLOSE_DT`?
2. What is the approved handling of multiple date formats and the month-shifted records?
3. Why does `RESOLVED_DT` frequently precede `REG_DT`?
4. Why does `CLOSE_DT` precede `RESOLVED_DT` in some records?
5. What is the canonical category mapping?
6. What is the canonical zone mapping?
7. What should happen to `TANKER REQUEST` records?
8. How should duplicate complaints logged through multiple channels be represented?
9. How should the differently structured September export be handled?
10. What are the approved rejection reason codes and severity levels?

## 9. Acceptance Criteria

- Every monthly file is structurally checked.
- Every row receives a documented processing outcome.
- Failed rows are retained separately with reason codes.
- Warnings are distinguishable from rejected records.
- No silent dropping or correction occurs.
- Row accounting reconciles for every file.
- Monthly quality notes report counts by reason code.
- Personal information is excluded from logs, screenshots, reports and version control.
- Raw client files remain unchanged and excluded from Git.
- Business-rule-dependent transformations are documented and approved before production use.
- Validation tests cover normal, missing, invalid and boundary-case records.

## 10. Implementation Boundary

The validation workstream will own:

- The validation engine.
- Validation reason codes and warning classification.
- Unit tests for validation rules.
- Data-quality profiling and validation findings.
- Validation documentation.

Loader and warehouse interfaces will be coordinated with the respective teammates before integration.

The validation module must not independently modify ingestion, warehouse or dashboard implementation files.

Integration will follow an agreed interface contract.

## 11. Current Implementation Status

| Component | Current status |
|---|---|
| Validation specification | Draft v0.2 |
| Initial validation engine | Implemented |
| Unit tests | 19 tests passing |
| Statement coverage | 100% (62/62 statements) |
| Python module import | Verified |
| Actual dataset validation | Executed on 12 monthly files |
| Row accounting | Reconciled for all monthly files |
| Date profiling | Completed |
| RESOLVED_DT business semantics | Pending clarification |
| Canonical category and zone mappings | Pending approval |
| Final reason-code catalogue | Pending approval |
| Loader integration | Pending interface agreement |
| Production acceptance | Pending |

**Document status:** Draft for team review. Technical baseline established; business-rule and reason-code approval pending.
