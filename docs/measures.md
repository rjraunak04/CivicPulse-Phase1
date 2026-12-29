# CivicPulse Phase 1 — KPI Measure Definitions & Client Agreement

## Purpose
Centralized KPI calculations in `metrics/measures.py` and dashboard metrics in `dashboard/data.py`.

## Five KPIs (Client-Agreed Definitions)

1. **Complaint Volume:** Count distinct non-empty `COMP_NO` for records passing validation checks (`raw_complaints`), excluding `TEST`, `TANKER REQUEST`, and `BILLING` rows. *(Tanker requests are reported separately by zone; monthly billing counts are reported separately.)*
2. **Median Resolution Time:** Median duration in hours from `REG_DT` to `RESOLVED_DT` (from April 2026 onward), or `CLOSE_DT - 3 days` for November 2025 – March 2026 where `RESOLVED_DT` is unavailable, excluding `TEST`, `TANKER REQUEST`, `BILLING`, and failed rows.
3. **P90 Resolution Time:** 90th percentile of the same eligible resolution durations (`REG_DT` to `RESOLVED_DT`, or `CLOSE_DT - 3 days` for November 2025 – March 2026), in hours, reported as a single figure with calculation notes.
4. **Open Backlog:** Count distinct non-empty `COMP_NO` with `OPEN` or `IN PROGRESS` status at the month-end snapshot, excluding `TEST`, `TANKER REQUEST`, `BILLING`, and failed rows, shown overall and by zone.
5. **SLA Compliance:** Percentage of eligible completed complaints resolved within category-specific allowed hours using the `RESOLVED` endpoint (`RESOLVED_DT`, or `CLOSE_DT - 3 days` pre-April 2026) and the same exclusions. `LEAKAGE` SLA is **48 hours** through 31 March 2026 and **24 hours** from 1 April 2026. Reported at both **complaint level** and **incident level** (incident resolved when 90% of its complaints are resolved).

## Data Handling Rules
- Only count records that passed validation checks (`raw_complaints`).
- Exclude `TEST`, `TANKER REQUEST`, and `BILLING` rows from service complaint and SLA measures.
- Report `TANKER REQUEST` counts separately by zone and `BILLING` counts separately by month.
- Exclude empty complaint references and invalid, missing, or negative durations from duration calculations.
- Preserve duplicate source records; count distinct `COMP_NO` per measure.
- Preserve immutable month-end snapshots for regulator returns; later corrections appear as a new version rather than overwriting prior returns.
- Do not modify input DataFrames or expose consumer PII (`CONSUMER`, `MOBILE`).

## Client Agreement & Written Replies

**Client Contact:** Rekha Chouhan, Head of Customer Services (Kshipra Jal Seva Limited)  
**Reply Date:** 2026-12-29

| Measure / Question | Agreement Status | Summary of Written Client Decision |
|---|---|---|
| 1. Complaint Volume | **Agreed (with exclusions)** | Count distinct `COMP_NO` for rows passing checks; exclude `TEST`, `TANKER REQUEST`, and `BILLING`. Report tanker counts separately by zone. |
| 2. Median Resolution Time | **Agreed (endpoint = RESOLVED)** | Endpoint is `RESOLVED_DT` (not `CLOSE_DT`, which is a 3-day system timer). For Nov 2025 – Mar 2026, use `CLOSE_DT - 3 days` and state the adjustment. |
| 3. P90 Resolution Time | **Agreed** | Use the exact same durations and exclusions as Median Resolution Time; report as one figure and state how it was calculated. |
| 4. Open Backlog | **Agreed** | Distinct `OPEN` / `IN PROGRESS` complaints passing checks (excluding `TEST`, `TANKER REQUEST`, `BILLING`) at month-end snapshot, also shown by zone. |
| 5. SLA Compliance | **Agreed (with date split)** | Same endpoint, exclusions, and clock as Median; `LEAKAGE` target is `48 hrs` until 31 Mar 2026 and `24 hrs` from 1 Apr 2026. Show per complaint and per incident. |
| Working-hours & Holidays | **Pending Sunita Joshi** | Rekha is confirming official working hours and holidays with Sunita Joshi once affected months/zones are listed. |
| Incident 6-hour Window & Resolution | **Partially Agreed** | Incident resolved at **90%** of complaints resolved. 6-hour window start (first vs. previous complaint) pending confirmation with Sunita Joshi. |
| Monthly Regulator Snapshots | **Agreed** | Month-end snapshots remain fixed once issued; later corrections appear as a new version, not an overwrite. |

### Verbatim Written Replies from Rekha Chouhan

> **On the Five Measures:**
> 1. "Counting distinct complaint numbers is right, but please also leave out tanker requests. They are requests for service, not complaints, and I will want the tanker count reported separately by zone. Only rows that passed the checks should count. When can I expect your reply to my change request on the summer preparedness note? I need to know the effort and risk before the December release."
> 2. "The endpoint is RESOLVED, not CLOSED, because CLOSED is only the system's three-day timer."
> 3. "Use the same durations as the median, so the 90th percentile covers the same complaints: REG_DT to RESOLVED, in hours, with tanker requests and failing rows left out. Please report it as one figure and say how it was calculated. Note that RESOLVED_DT only exists from April 2026, so for earlier months use CLOSE_DT minus three days and state that in the report."
> 4. "Yes, that is the right basis, with the same exclusions: no TEST category rows, no tanker requests, and only rows that passed the checks. Please count each complaint once, as at the month-end snapshot. I also need the open backlog shown by zone, so the regulator figure and the Monday review figure match."
> 5. "Compliance should be measured against the time allowed for each complaint type in the targets file, using the same RESOLVED endpoint, exclusions and clock as the median. Leak repair was 48 hours until 31 March 2026 and 24 hours from 1 April 2026, so the earlier months need the 48-hour figure. Please show the result both per complaint and per incident, as our rule requires for every measure."
>
> **On Additional Clarifications:**
> 1. "Use RESOLVED_DT as the end point wherever it exists. It is only available from April 2026, so for November 2025 to March 2026 use CLOSE_DT minus three days, because CLOSE_DT is the system's three-day timer that follows resolution. Please state that adjustment in the report for those months so the regulator can see it."
> 2. "Yes, exclude both from the service SLA measures. Tanker requests are requests for service, not complaints, so they must be left out of the complaint measures, though Mr. Parmar still wants a count of them by zone shown separately. Billing is not a service complaint, so it should not be in the time-to-close or time-allowed figures either. If billing rows appear in the data, please tell me how many there are for each month."
> 3. "I will check the official working hours and the public holiday list with Sunita Joshi and send them to you. Please tell me which months and zones the working-hours figures must cover, so I confirm only the holidays that affect them."
> 4. "An incident is resolved when 90 per cent of its complaints are resolved. Ms. Joshi does not want one forgotten complaint to hold an incident open for weeks. I will check with Sunita Joshi whether the six-hour window starts from the first complaint or the previous one, and I will confirm that to you."
> 5. "Yes. Each month's return to the regulator must stay fixed once it is issued, so later loads must not change earlier months. Please store each month's figures as a snapshot taken at that month-end, and show in the report which snapshot each return uses. If a later load corrects an earlier month, that should appear as a new version, not an overwrite."

## Dashboard Review Figures & Reproducing Queries
- Recorded figures: [docs/review_figures.md](review_figures.md)
- Stored SQL queries: [sql/review_figures.sql](../sql/review_figures.sql)

## Code and Tests
- Implementation: `metrics/measures.py`, `dashboard/data.py`
- Tests: `tests/test_measures.py`, `tests/test_review_figures.py`, `tests/test_dashboard.py`
- Verification: `python -m pytest -q tests/test_measures.py tests/test_review_figures.py tests/test_dashboard.py`
