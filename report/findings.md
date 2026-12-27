# Leak Repair Findings Report

**Client:** Kshipra Jal Seva Limited (KJSL)  
**Project:** CivicPulse Phase 1 — Data Foundation and Service Analytics  
**Analysis period:** April–October 2026  
**Prepared:** 27 December 2026  
**Status:** Provisional diagnostic analysis — not an official SLA compliance determination

## 1. Executive answer

The available records indicate that **Zones 11, 10 and 9 have the highest shares of valid leakage complaints taking more than 24 calendar hours from registration to repair completion**: 82.46% (47/57), 79.37% (50/63) and 74.63% (50/67), respectively. Zone 4 has the largest usable sample (174 complaints) and a 73.56% calendar-hour screen (128/174). Across April–October 2026, the monthly screen rises from 62.35% in April (53/85) to 71.54% in October (88/123), a 9.19 percentage-point increase. These are **calendar-hour diagnostic flags only**; the target reference specifies 24 **working** hours, and an approved working-hours calendar was not available. Therefore, this analysis identifies zones for investigation but does not establish contractual SLA breaches.

## 2. Scope and method

- Loaded the 12 monthly complaint exports covering November 2025–October 2026.
- Selected leakage records using the script's explicit category aliases: `LEAKAGE`, `LEAKAGE.`, `LEAK` and `LEAKAGE - MAIN LINE`.
- Used `RESOLVED_DT` as the repair-completion timestamp and calculated elapsed hours from `REG_DT`. `CLOSE_DT` was not used as the repair-completion timestamp.
- Aggregated repeated source rows by complaint reference (`COMP_NO`) before calculating complaint-level results.
- Normalized superficial zone-label variants (for example, `ZONE 4`, `Zone 4`, `Z-04` and `ZONE-4` to `Zone 4`). Zones 7A and 7B remain separate.
- Compared elapsed calendar hours with the target reference value of 24 hours only to create a provisional diagnostic screen.
- The analysis script selects only `COMP_NO`, `REG_DT`, `RESOLVED_DT`, `COMP_TYPE` and `ZONE`; consumer names and mobile numbers are not included in report outputs.

### Data coverage and timestamp quality

| Measure | Count |
|---|---:|
| Monthly source rows | 31,845 |
| Leakage source rows | 9,384 |
| Distinct leakage complaint references | 9,146 |
| Valid non-negative durations | 887 |
| Negative durations | 4,568 |
| Missing `RESOLVED_DT` | 3,691 |
| Valid April–October analysis sample | 887 |

Only 887 complaint references had a usable, non-negative duration. The negative and missing timestamp counts are material and limit how representative the screened records may be of all leakage complaints.

## 3. Zone screening

| Zone | Valid complaints (n) | >24 calendar h (n) | Median elapsed h | P90 elapsed h | >24 calendar h (%) |
|---|---:|---:|---:|---:|---:|
| Zone 11 | 57 | 47 | 47.75 | 2,330.42 | 82.46% |
| Zone 10 | 63 | 50 | 59.58 | 2,592.21 | 79.37% |
| Zone 9 | 67 | 50 | 49.00 | 172.39 | 74.63% |
| Zone 4 | 174 | 128 | 58.37 | 2,095.76 | 73.56% |
| Zone 7B | 67 | 49 | 59.88 | 443.58 | 73.13% |
| Zone 8 | 51 | 36 | 45.12 | 1,495.03 | 70.59% |
| Zone 3 | 69 | 46 | 45.25 | 668.10 | 66.67% |
| Zone 2 | 48 | 31 | 43.69 | 885.47 | 64.58% |
| Zone 12 | 50 | 32 | 40.87 | 1,363.21 | 64.00% |
| Zone 7A | 47 | 30 | 40.55 | 247.46 | 63.83% |
| Zone 6 | 57 | 36 | 38.00 | 1,224.36 | 63.16% |
| Zone 1 | 57 | 33 | 29.87 | 172.49 | 57.89% |
| Zone 5 | 45 | 25 | 45.65 | 2,096.26 | 55.56% |

The ranking is based on the share of valid records exceeding 24 calendar hours, not on confirmed working-hour SLA breaches. Zone 4 has the largest sample and should be considered alongside the highest-rate zones when prioritising investigation. The zone table excludes 35 valid-duration complaints whose zone was unavailable or could not be normalized; the monthly table includes them.

![Zone calendar-hour screening](charts/zone_calendar_hour_screen.png)

## 4. Monthly trend

| Month | Valid complaints (n) | >24 calendar h (n) | Median elapsed h | >24 calendar h (%) |
|---|---:|---:|---:|---:|
| 2026-04 | 85 | 53 | 43.30 | 62.35% |
| 2026-05 | 101 | 67 | 42.87 | 66.34% |
| 2026-06 | 135 | 87 | 39.52 | 64.44% |
| 2026-07 | 144 | 104 | 53.33 | 72.22% |
| 2026-08 | 160 | 115 | 51.54 | 71.88% |
| 2026-09 | 139 | 103 | 43.22 | 74.10% |
| 2026-10 | 123 | 88 | 50.42 | 71.54% |

The provisional screen is higher in October than in April by 9.19 percentage points. It peaks in September at 74.10% (103/139) during the displayed period.

![Monthly calendar-hour trend](charts/monthly_calendar_hour_trend.png)

## 5. Data-quality implications

- Negative durations (4,568) indicate that the recorded resolution timestamp precedes registration after parsing. These records are excluded from elapsed-time calculations and should be investigated rather than silently corrected.
- Missing resolution timestamps (3,691) cannot contribute to completed-repair duration analysis.
- Very large P90 values in several zones indicate a long upper tail and/or potential timestamp anomalies. They should be checked against source records before operational conclusions are drawn.
- Repeated complaint references exist in the source data. The script aggregates by `COMP_NO`; any inconsistent zone, registration timestamp or resolution timestamp across duplicate rows could affect the resulting complaint-level record and merits a dedicated reconciliation check.
- Zone 7A and Zone 7B are intentionally kept separate. No client-approved roll-up rule was available.

![Resolution timestamp quality](charts/resolution_timestamp_quality.png)

## 6. Recommendations

1. **Prioritise an operational review of Zones 11, 10 and 9**, and include Zone 4 because it has the largest usable sample. Review work allocation, crew availability, parts constraints and hand-off delays before assigning causes.
2. **Resolve the timestamp-quality problem before publishing an SLA score.** Investigate missing and negative `RESOLVED_DT` values with the source-system owner; preserve original records and document any approved correction rules.
3. **Obtain client approval for the working-hours calendar and zone mapping rules.** Confirm working days, operating hours, holidays, pause/resume rules and whether any zone roll-ups are permitted. Then recalculate the contractual 24-working-hour SLA measure.

## 7. Reproducibility and evidence

Run from the repository root:

```bash
python report/analyze_leaks.py
```

The script reads the 12 monthly CSV files and `data/raw/KJSL_complaints_targets.csv`, then writes:

- `report/zone_screening.csv`
- `report/monthly_screening.csv`
- `report/charts/zone_calendar_hour_screen.png`
- `report/charts/monthly_calendar_hour_trend.png`
- `report/charts/resolution_timestamp_quality.png`

The tables in this report are transcribed from the generated CSV outputs. The source files remain local; do not commit raw client data or database files.

## 8. Interpretation caveat

The target reference says `24 WORKING` hours. This report uses **24 calendar hours as a diagnostic proxy only** because an approved working-hours calendar and clock rules were not supplied. The percentages above must not be described as official SLA breach rates, regulatory compliance rates or confirmed late-repair rates. The small usable sample relative to all leakage complaint references and the timestamp-quality issues further limit generalisation.
