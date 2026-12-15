# CivicPulse Phase 1 --- Data Validation and Reject Handling Design

**Project:** Service Analytics Platform for Kshipra Jal Seva Limited\
**Release:** 1.0\
**Workstream owner:** Data Validation\
**Status:** Draft for team review --- not approved for production\
**Related documents:** `docs/validation_spec.md`, `docs/design.docx`,
CivicPulse BRD v1.0

------------------------------------------------------------------------

## 1. Purpose and scope

This document proposes the design for the Data Validation workstream. It
covers row validation, warning and rejection classification, reject
retention, row accounting, validation tests, and the interface required
for later loader integration.

The workstream owns:

-   The validation engine and its unit tests.
-   Validation reason codes and warning classification.
-   Data-quality profiling and validation findings.
-   Reject-handling design and documentation.

The workstream does **not** independently implement or modify the
monthly ingestion loader, warehouse model, or dashboard. Those
interfaces must be agreed with their respective owners before
integration.

## 2. Requirements

The design addresses these BRD requirements:

  -----------------------------------------------------------------------
  BRD reference           Requirement             Design response
  ----------------------- ----------------------- -----------------------
  R4                      Check every row for     Apply documented
                          structure, valid        structural,
                          values, and logical     required-field, value,
                          sense                   and date checks

  R5                      Set failed rows aside   Retain rejected-row
                          with a reason code; do  identity and original
                          not drop or silently    source reference, with
                          correct them            one or more reason
                                                  codes

  R6                      Rows read = rows        Reconcile counts for
                          loaded + rows set aside each source file

  R7                      Monthly data-quality    Produce privacy-safe
                          note with reason-code   counts and
                          counts and examples     representative examples
  -----------------------------------------------------------------------

The BRD also states that raw source files must not be changed and that
personal names and phone numbers must not appear in logs, reports,
screenshots, or the repository.

## 3. Proposed processing architecture

``` text
Monthly source CSV
       |
       v
Structural and schema checks
       |
       v
Row-level validation
       |
       +--------------------+
       |                    |
       v                    v
 Valid rows             Rejected rows
       |                    |
       v                    v
 Loader hand-off        Reject persistence
       |                    |
       +---------+----------+
                 |
                 v
        Per-file reconciliation
                 |
                 v
       Data-quality summary
```

Warnings are recorded separately from rejection outcomes. A warning
alone must not move a row into the rejected set unless an approved rule
explicitly changes its treatment.

The validation module must not modify the source CSV or silently
overwrite source values. Any future normalization or correction must be
an explicit, documented transformation with an agreed reason and
approval.

## 4. Validation rules and classification

### 4.1 Structural checks

-   Confirm that the input can be read.
-   Confirm that the expected complaint columns are present.
-   Report missing or unexpected columns as file-level structural
    issues.
-   Do not silently rename, remove, or synthesize source columns.

Expected monthly complaint columns:

`COMP_NO, REG_DT, CLOSE_DT, COMP_TYPE, ZONE, STATUS, SOURCE, CONSUMER, MOBILE, LOCALITY, RESOLVED_DT`

### 4.2 Required-field and date checks

The current validation specification identifies these required fields:

-   `COMP_NO`
-   `REG_DT`
-   `COMP_TYPE`
-   `STATUS`
-   `SOURCE`

Date checks include parseability of `REG_DT`, `CLOSE_DT`, and nonblank
`RESOLVED_DT`. A blank `CLOSE_DT` can be valid for an open complaint.
Missing `RESOLVED_DT` must not independently cause rejection.

### 4.3 Warning versus rejection

The following treatment is supported by the current validation
specification. Items marked pending must not be treated as approved
business rules.

  ------------------------------------------------------------------------
  Condition               Proposed treatment      Status
  ----------------------- ----------------------- ------------------------
  Missing required        Reject with a specific  Existing validation
  identifier              reason code             rule; confirm catalogue

  Missing required        Reject with a specific  Existing validation
  registration date       reason code             rule; confirm catalogue

  Invalid registration    Reject with a specific  Existing validation
  date                    reason code             rule; confirm catalogue

  Missing required        Reject with a specific  Existing validation
  category, status, or    reason code             rule; confirm catalogue
  source                                          

  Invalid nonblank        Reject or warning       Requires review
  closure date            according to approved   
                          rule                    

  Missing closure date    Do not reject solely    Supported for open
                          for being blank         complaints

  Missing `RESOLVED_DT`   Do not reject solely    Explicitly stated in
                          for being blank         specification

  `RESOLVED_DT` earlier   Warning                 Pending source/business
  than `REG_DT`                                   clarification

  `CLOSE_DT` earlier than Warning                 Pending source/business
  `RESOLVED_DT`                                   clarification

  `CLOSE_DT` earlier than Provisional rejection   Requires source-data and
  `REG_DT`                candidate               business-rule
                                                  verification

  Repeated `COMP_NO`      Flag for investigation; Approval pending
                          do not automatically    
                          reject                  

  Missing `ZONE`          Report as               BRD requirement
                          `Unallocated`; do not   
                          reject solely for       
                          missing zone            

  `TEST` record           Track separately as a   BRD requirement
                          non-complaint           
                          treatment; do not       
                          silently discard        

  Billing record          Exclude from complaint  BRD requirement
                          measures and account    
                          for separately          

  Category spelling       Do not silently         Approval/clarification
  variation, unknown      normalize; await        pending
  zone/status/source, or  approved mapping or     
  `TANKER REQUEST`        client decision         
  ------------------------------------------------------------------------

The initial validation baseline in `validation_spec.md` reports 31,845
rows read, 31,293 provisionally valid, and 552 provisionally rejected,
all initially assigned `CLOSE_BEFORE_REG`. These figures are a
provisional baseline, not production-approved rejection outcomes. The
specification explicitly says the timestamp semantics and this rule
require verification.

## 5. Reason-code catalogue

The existing validation implementation contains reason codes including:

-   `MISSING_COMP_NO`
-   `MISSING_REG_DT`
-   `INVALID_REG_DT`
-   `MISSING_COMP_TYPE`
-   `MISSING_STATUS`
-   `MISSING_SOURCE`
-   `INVALID_CLOSE_DT`
-   `INVALID_RESOLVED_DT`
-   `CLOSE_BEFORE_REG`

These are implementation-level codes currently present in the validator.
The validation specification states that the final controlled
reason-code catalogue, severity, corrective action, and
reject-versus-warning treatment are still pending approval.

Therefore:

1.  Do not describe the current catalogue as client-approved.
2.  Keep warning codes distinguishable from rejection codes.
3.  Document each code's description and applicable rule.
4.  Do not convert a warning into a rejection without an approved rule
    change.
5.  Preserve all applicable reasons for a rejected record; do not
    silently keep only the first reason.

## 6. Reject-retention design

### 6.1 Design principles

-   Retain a rejected record's source identity and original source
    reference.
-   Record the source filename and source row number so the original row
    can be located in the unchanged raw CSV.
-   Record every applicable rejection reason.
-   Do not silently correct or overwrite source values.
-   Keep warning-only records out of the rejected-record count.
-   Do not expose personal information in logs, reports, screenshots, or
    Git.

### 6.2 Proposed DuckDB logical tables

The following is a proposed logical design, subject to team review and
the BRD privacy requirement. It is not yet an implemented or approved
schema.

**`rejected_records` --- one row per rejected source record**

  -----------------------------------------------------------------------
  Column                              Purpose
  ----------------------------------- -----------------------------------
  `reject_id`                         Unique identifier for the retained
                                      rejection record

  `source_file`                       Original monthly CSV filename

  `source_row_number`                 Row position in the source file,
                                      using a documented 1-based
                                      convention

  `rejected_at`                       Processing timestamp

  `validation_run_id`                 Identifier for the validation
                                      execution
  -----------------------------------------------------------------------

**`rejection_reasons` --- one row per reason attached to a rejected
record**

  Column          Purpose
  --------------- -------------------------------------------
  `reject_id`     Reference to `rejected_records.reject_id`
  `reason_code`   Controlled validation reason code

This parent-child structure supports multiple reasons for one rejected
record without counting that source record multiple times in row
accounting.

### 6.3 Personal-data constraint

The monthly source files contain `CONSUMER` and `MOBILE`. The BRD
prohibits names and phone numbers from appearing outside the raw files.
Consequently, the proposed reject tables must not duplicate those
fields. The source filename and row number provide a reference back to
the unchanged raw row for authorized investigation.

The team must confirm that this source-reference approach satisfies the
requirement to retain rejected records for investigation. Access to raw
files must remain restricted. No personal data may be copied into logs,
examples, reports, or version control.

### 6.4 SQL investigation examples

After the proposed tables are implemented, a reviewer should be able to
retrieve rejected records and their reasons with a query of this form:

``` sql
SELECT
    r.source_file,
    r.source_row_number,
    rr.reason_code
FROM rejected_records AS r
JOIN rejection_reasons AS rr
  ON rr.reject_id = r.reject_id
WHERE r.source_file = 'KJSL_complaints_2026_03.csv'
ORDER BY r.source_row_number, rr.reason_code;
```

The query returns source references and reason codes, not consumer
personal information.

## 7. Row accounting

For each monthly file, record:

-   `rows_read`
-   `rows_loaded`
-   `rows_rejected` (distinct rejected source records, not the number of
    reason rows)
-   `rows_set_aside`
-   `accounting_reconciled`

The mandatory reconciliation is:

``` text
rows_read = rows_loaded + rows_set_aside
```

For this workstream, `rows_set_aside` must count distinct rejected
source records. If a record has three reason codes, it is still one
rejected record.

Business exclusions such as `TEST` or billing records must be separately
identified and accounted for according to the agreed processing
contract. They must not disappear from the accounting equation.

## 8. Data-quality reporting

The monthly data-quality note should include:

-   Rows read, loaded, and set aside.
-   Reconciliation result.
-   Counts by rejection reason code.
-   Warning counts separately from rejection counts.
-   Representative examples without personal information.
-   File-level structural issues and unresolved business-rule questions.

The reason-code count may exceed the number of rejected records when one
record has multiple reasons. The report must label these as reason
occurrences, not rejected-row counts.

## 9. Testing and acceptance criteria

Tests for this workstream should verify:

1.  Each documented validation rule has a test.
2.  Valid rows remain valid.
3.  Invalid rows are retained with the expected reason code.
4.  Multiple reasons can be retained for one source record.
5.  Warning-only conditions do not become rejections.
6.  Original source values are not modified by validation.
7.  Source filename and source row number are retained.
8.  SQL can retrieve a known rejected source reference and its reason.
9.  A rejected record is counted once even when it has multiple reason
    codes.
10. Per-file row accounting reconciles.
11. Empty input and files with no rejected records are handled.
12. Logs and quality examples do not expose `CONSUMER` or `MOBILE`.

The workstream is ready for integration review when the tests pass, the
reason-code and warning treatment is documented, and the loader
interface has been agreed with the loader owner.

## 10. Risks and pending decisions

  -----------------------------------------------------------------------
  Risk or open decision               Required action
  ----------------------------------- -----------------------------------
  `CLOSE_BEFORE_REG` is provisional   Verify source data and business
                                      meaning before production approval

  Final reason-code catalogue is      Agree codes, severity,
  pending                             descriptions, and corrective action

  Date semantics are unresolved       Confirm meaning of `REG_DT`,
                                      `RESOLVED_DT`, and `CLOSE_DT`

  Category and zone mappings are      Obtain approved canonical mappings
  pending                             

  `TANKER REQUEST` treatment is open  Obtain client clarification

  September export differs            Investigate structural differences
                                      before final acceptance

  Loader integration interface is     Agree function inputs, outputs, and
  pending                             row-number convention with loader
                                      owner

  Reject source-reference approach    Confirm that source filename and
  and privacy                         row number plus restricted raw-file
                                      access meet investigation needs
  -----------------------------------------------------------------------

## 11. Implementation boundary and ownership

The validation workstream will implement and test validation and
reject-handling functionality in its own modules. It will not
independently modify the loader, warehouse, or dashboard modules.

The loader owner and validation owner must agree on an interface that
passes the source filename, source row identity, validation result, and
per-file counts. Integration should occur through a reviewed change
after the interface is agreed.

## 12. Document status

**Draft for team review.** This document records the proposed validation
and reject-handling design. It does not claim approval of pending
business rules, the final reason-code catalogue, the proposed DuckDB
schema, or the loader integration contract.
