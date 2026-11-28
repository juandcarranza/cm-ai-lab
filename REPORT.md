# RFI Log Analysis: Canyon View Medical Office Building

**Data as of:** October 30, 2026 (data export date)
**Script:** `rfi_analysis.py` · **Tables:** `outputs/`

**How the numbers were calculated**
- All durations are **calendar days**.
- **Void RFIs (12) are left out of every measure.** That leaves 238 RFIs: 221 Closed and 17 Open.
- No data problems were found. Every Closed RFI has an answer date, no answer is dated before its RFI was submitted, and every due date matches its priority rule.

## Key findings

1. **RFIs take about 8 days to answer, and fewer than half come back on time.** The average is 8.4 days and the median is 6. Only 103 of 221 (47%) were answered by their due date.
2. **MEP is the bottleneck.** Fire Protection, Mechanical, Electrical and Plumbing are the four slowest disciplines, at 9.4–11.3 days on average. Only 24–42% of their RFIs come back on time. Structural (5.2 days) and Civil (6.6 days) are the fastest.
3. **12 of the 13 past-due open RFIs sit with the MEP Engineer**, and 9 of those are more than 3 months overdue.
4. **RFI volume peaked in May 2026** with 32 RFIs. Since then it has held steady at about 18–25 a month.

## 1. Days to answer

![Average calendar days to answer an RFI, by discipline](outputs/avg_days_by_discipline.png)

**By who must answer:**

| Assigned to | RFIs answered | Average days | Median days | Longest | On time |
|---|---|---|---|---|---|
| Owner | 8 | 17.2 | 11 | 42 | 12.5% |
| MEP Engineer | 93 | 10.2 | 9 | 26 | 29.0% |
| Architect | 66 | 7.0 | 5 | 32 | 59.1% |
| Civil Engineer | 21 | 6.6 | 5 | 22 | 71.4% |
| Structural Engineer | 33 | 5.0 | 4 | 11 | 63.6% |

- **The Owner is the slowest to answer**, but this rests on only 8 RFIs. One RFI (RFI-211, Owner IT room equipment layout, 42 days) pulls the average up, which is why the median (11 days) is much lower than the average (17.2 days). Owner decisions are still worth tracking, because 7 of the 8 came back late.
- **The MEP Engineer has the biggest impact on the project.** They handle the most RFIs (93), take about 10 days on average, and answer fewer than 1 in 3 on time.

Full tables: `outputs/days_to_answer_by_discipline.csv` and `outputs/days_to_answer_by_assigned_to.csv`.

## 2. Open RFIs past due (as of 10/30/2026)

Of the 17 open RFIs, **13 are past due** and 4 are not yet due. An RFI counts as past due when its due date is before 10/30/2026.

| RFI | Subject | Assigned to | Priority | Due | Days overdue |
|---|---|---|---|---|---|
| RFI-079 | Light fixture type missing in Room 213 | MEP Engineer | Low | 2026-04-02 | 211 |
| RFI-093 | RTU-2 curb dimension mismatch | MEP Engineer | Low | 2026-04-23 | 190 |
| RFI-124 | Fire riser room clearance | MEP Engineer | Medium | 2026-05-20 | 163 |
| RFI-122 | Smoke damper access at corridor Level 2 | MEP Engineer | Low | 2026-05-22 | 161 |
| RFI-139 | VAV box access clearance in Room 425 | MEP Engineer | Medium | 2026-06-03 | 149 |
| RFI-145 | Condensate drain routing at Level 2 | MEP Engineer | Medium | 2026-06-11 | 141 |
| RFI-155 | Exhaust fan EF-1 location | MEP Engineer | Medium | 2026-06-22 | 130 |
| RFI-158 | Sink rough-in height in Room 336 | MEP Engineer | Low | 2026-07-02 | 120 |
| RFI-176 | RTU-12 curb dimension mismatch | MEP Engineer | Medium | 2026-07-22 | 100 |
| RFI-224 | Receptacle heights in Exam 312 | MEP Engineer | Medium | 2026-09-24 | 36 |
| RFI-233 | Receptacle heights in Exam 118 | MEP Engineer | Medium | 2026-10-09 | 21 |
| RFI-243 | Receptacle heights in Exam 104 | MEP Engineer | Low | 2026-10-29 | 1 |
| RFI-248 | Window sill height in Room 334 | Architect | High | 2026-10-29 | 1 |

- 6 of the 13 have cost impact marked **TBD**. These are open cost exposures.
- RFI-124 and RFI-122 have subjects that match other RFIs flagged in the earlier duplicate check. Before following up, check whether they repeat questions that were already answered.

Full list: `outputs/open_rfis_past_due.csv` and `outputs/past_due_by_assigned_to.csv`.

## 3. RFIs submitted per month (Void excluded)

| Month | RFIs | | Month | RFIs |
|---|---|---|---|---|
| Nov 2025* | 5 | | May 2026 | **32** |
| Dec 2025 | 17 | | Jun 2026 | 24 |
| Jan 2026 | 18 | | Jul 2026 | 19 |
| Feb 2026 | 13 | | Aug 2026 | 25 |
| Mar 2026 | 24 | | Sep 2026 | 18 |
| Apr 2026 | 24 | | Oct 2026* | 19 |

\*Partial months. Work started 11/3/2025 (the first RFI is dated 11/14), and the data stops on 10/30/2026.

The average is about 20 RFIs a month. Volume rose from spring 2026 and peaked in May, which likely lines up with MEP rough-in and interior work. That is the same work where answers are slowest.

Full table: `outputs/rfis_per_month.csv`.
