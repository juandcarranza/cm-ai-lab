"""
rfi_analysis.py
---------------
Answers three questions about the RFI log (rfi_log.csv):

  1. How many days do RFIs take to get answered, by discipline and by
     who they are assigned to?
  2. Which open RFIs are past due as of the data export date (2026-10-30)?
  3. How many RFIs were submitted each month?

Choices used (agreed before writing this script):
  - All durations are CALENDAR days (weekends and holidays count).
  - Void RFIs (withdrawn or duplicate) are left out of EVERY measure.
  - "As of" date is the data export date from README.md: 2026-10-30,
    not today's date.
  - "Past due" means the due date is BEFORE 2026-10-30. An RFI due on
    2026-10-30 itself is not late yet.
  - Rows with data problems are listed and left out of the math.

The script only READS rfi_log.csv. All results are saved in outputs/.

Run it with:   python rfi_analysis.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")            # draw charts straight to files (no pop-up window)
import matplotlib.pyplot as plt  # matplotlib = the Python library for charts
import pandas as pd              # pandas = the Python library for tables

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
INPUT_FILE = Path("rfi_log.csv")
OUTPUT_DIR = Path("outputs")
AS_OF = pd.Timestamp("2026-10-30")   # data export date from README.md
PRIORITY_DAYS = {"High": 3, "Medium": 7, "Low": 10}  # answer windows from README.md

OUTPUT_DIR.mkdir(exist_ok=True)      # create outputs/ if it is missing


def section(title):
    """Print a heading so the printed results are easy to scan."""
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# ---------------------------------------------------------------------------
# Step 0: Load the data and turn the date text into real dates
# ---------------------------------------------------------------------------
df = pd.read_csv(INPUT_FILE)

# errors="coerce" means: if a cell is not a valid date, leave it blank (NaT)
# instead of crashing. Blank date_answered cells also become NaT.
for col in ["date_submitted", "date_required", "date_answered"]:
    df[col] = pd.to_datetime(df[col], errors="coerce")

section("STEP 0 - Data loaded")
print(f"Rows in log: {len(df)}")
print("Status counts:")
print(df["status"].value_counts().to_string())

# ---------------------------------------------------------------------------
# Step 0b: Leave out Void RFIs (they were withdrawn, not real work items)
# ---------------------------------------------------------------------------
void_count = (df["status"] == "Void").sum()
rfis = df[df["status"] != "Void"].copy()
print(f"\nVoid RFIs left out of every measure: {void_count}")
print(f"RFIs used in the analysis: {len(rfis)}")

# ---------------------------------------------------------------------------
# Step 0c: Data quality checks. Problem rows are listed, not silently fixed.
# ---------------------------------------------------------------------------
section("STEP 0c - Data quality checks")

problems = []  # we collect a list of (rfi_id, problem description)

# Closed RFIs should have an answer date.
for rid in rfis.loc[(rfis["status"] == "Closed") & rfis["date_answered"].isna(), "rfi_id"]:
    problems.append((rid, "Closed but no date_answered"))

# Open RFIs should NOT have an answer date.
for rid in rfis.loc[(rfis["status"] == "Open") & rfis["date_answered"].notna(), "rfi_id"]:
    problems.append((rid, "Open but has a date_answered"))

# An answer cannot come before the question was asked.
for rid in rfis.loc[rfis["date_answered"] < rfis["date_submitted"], "rfi_id"]:
    problems.append((rid, "date_answered is before date_submitted"))

# Missing submit or due dates.
for col in ["date_submitted", "date_required"]:
    for rid in rfis.loc[rfis[col].isna(), "rfi_id"]:
        problems.append((rid, f"missing {col}"))

problem_table = pd.DataFrame(problems, columns=["rfi_id", "problem"])
problem_table.to_csv(OUTPUT_DIR / "data_quality_problems.csv", index=False)
bad_ids = set(problem_table["rfi_id"])
if problem_table.empty:
    print("No data problems found.")
else:
    print(f"{len(bad_ids)} RFI(s) with problems (left out of the math):")
    print(problem_table.to_string(index=False))

# Information only: does the logged due date match the priority rule?
# (High = 3 days, Medium = 7, Low = 10.) We still TRUST the logged due date.
expected_due = rfis["date_submitted"] + pd.to_timedelta(
    rfis["priority"].map(PRIORITY_DAYS), unit="D")
mismatch = rfis[rfis["date_required"] != expected_due]
print(f"\nDue dates that don't match the priority rule: {len(mismatch)} "
      "(we use the logged date_required either way)")
if not mismatch.empty:
    print(mismatch[["rfi_id", "priority", "date_submitted", "date_required"]]
          .to_string(index=False))

# Remove problem rows before doing the math.
rfis = rfis[~rfis["rfi_id"].isin(bad_ids)]

# ---------------------------------------------------------------------------
# Question 1: Days to answer, by discipline and by assigned_to
# ---------------------------------------------------------------------------
section("QUESTION 1 - Calendar days to answer (Closed RFIs only)")

# Only Closed RFIs have an answer, so only they have a "days to answer".
closed = rfis[rfis["status"] == "Closed"].copy()

# Days to answer = answer date minus submit date, in calendar days.
closed["days_to_answer"] = (closed["date_answered"] - closed["date_submitted"]).dt.days

# Answered on time = answer came back on or before the due date.
closed["on_time"] = closed["date_answered"] <= closed["date_required"]
closed.to_csv(OUTPUT_DIR / "closed_rfis_with_days.csv", index=False,
              date_format="%Y-%m-%d")


def turnaround_table(group_col):
    """Build a summary table of days-to-answer for one grouping column."""
    table = closed.groupby(group_col).agg(
        rfis_answered=("days_to_answer", "size"),     # how many RFIs
        avg_days=("days_to_answer", "mean"),          # average
        median_days=("days_to_answer", "median"),     # middle value
        max_days=("days_to_answer", "max"),           # slowest one
        pct_on_time=("on_time", "mean"),              # share answered by due date
    )
    table["avg_days"] = table["avg_days"].round(1)
    table["pct_on_time"] = (table["pct_on_time"] * 100).round(1)
    return table.sort_values("avg_days", ascending=False)


by_discipline = turnaround_table("discipline")
by_assignee = turnaround_table("assigned_to")
by_discipline.to_csv(OUTPUT_DIR / "days_to_answer_by_discipline.csv")
by_assignee.to_csv(OUTPUT_DIR / "days_to_answer_by_assigned_to.csv")

print(f"Closed RFIs measured: {len(closed)}")
print(f"Overall: average {closed['days_to_answer'].mean():.1f} days, "
      f"median {closed['days_to_answer'].median():.0f} days, "
      f"{closed['on_time'].mean() * 100:.0f}% answered on time")
print("\nBy discipline:")
print(by_discipline.to_string())
print("\nBy assigned to:")
print(by_assignee.to_string())

# --- Chart: average days to answer by discipline ---------------------------
# Horizontal bars, sorted so the slowest discipline is on top.
# One series -> one color, no legend box needed; the title names it.
BAR_COLOR = "#257de0"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"

chart_data = by_discipline.sort_values("avg_days")  # smallest at bottom
fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
bars = ax.barh(chart_data.index, chart_data["avg_days"], color=BAR_COLOR, height=0.6)

# Write the value (and the RFI count) at the end of each bar.
for bar, (avg, n) in zip(bars, zip(chart_data["avg_days"], chart_data["rfis_answered"])):
    ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
            f"{avg:.1f}  (n={n})", va="center", fontsize=9, color=TEXT)

# Dashed line for the overall project average, for comparison.
overall_avg = closed["days_to_answer"].mean()
ax.axvline(overall_avg, color=TEXT_2, linestyle="--", linewidth=1)
# The label sits in a little empty band BELOW the bottom bar, so it does not
# run into the title.
ax.set_ylim(-1.1, len(chart_data) - 0.5)
ax.text(overall_avg + 0.1, -0.8, f"project average {overall_avg:.1f} days",
        color=TEXT_2, fontsize=8, va="center")

ax.set_title("Average calendar days to answer an RFI, by discipline",
             loc="left", fontsize=12, color=TEXT)
ax.set_xlabel("Calendar days (date answered minus date submitted)", color=TEXT_2)
ax.set_xlim(0, chart_data["avg_days"].max() * 1.25)
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)                        # grid behind the bars
for side in ["top", "right", "left"]:
    ax.spines[side].set_visible(False)        # remove the box around the chart
ax.spines["bottom"].set_color(GRID)
ax.tick_params(colors=TEXT_2, length=0)
ax.tick_params(axis="y", colors=TEXT)
fig.text(0.01, 0.01, "Closed RFIs only; Void RFIs excluded. n = number of RFIs.",
         fontsize=8, color=TEXT_2)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(OUTPUT_DIR / "avg_days_by_discipline.png")
plt.close(fig)

# ---------------------------------------------------------------------------
# Question 2: Open RFIs past due as of 2026-10-30
# ---------------------------------------------------------------------------
section(f"QUESTION 2 - Open RFIs past due as of {AS_OF:%Y-%m-%d}")

open_rfis = rfis[rfis["status"] == "Open"].copy()
past_due = open_rfis[open_rfis["date_required"] < AS_OF].copy()

# Days overdue = as-of date minus due date. Days open = as-of minus submitted.
past_due["days_overdue"] = (AS_OF - past_due["date_required"]).dt.days
past_due["days_open"] = (AS_OF - past_due["date_submitted"]).dt.days
past_due = past_due.sort_values("days_overdue", ascending=False)

past_due_cols = ["rfi_id", "subject", "discipline", "assigned_to", "priority",
                 "date_submitted", "date_required", "days_overdue", "days_open",
                 "cost_impact", "schedule_impact_days"]
past_due[past_due_cols].to_csv(OUTPUT_DIR / "open_rfis_past_due.csv", index=False,
                               date_format="%Y-%m-%d")

past_due_by_assignee = (past_due.groupby("assigned_to")
                        .agg(past_due_rfis=("rfi_id", "size"),
                             avg_days_overdue=("days_overdue", "mean"),
                             max_days_overdue=("days_overdue", "max"))
                        .round(1)
                        .sort_values("past_due_rfis", ascending=False))
past_due_by_assignee.to_csv(OUTPUT_DIR / "past_due_by_assigned_to.csv")

print(f"Open RFIs: {len(open_rfis)}")
print(f"Past due: {len(past_due)}   Not yet due: {len(open_rfis) - len(past_due)}")
print()
print(past_due[["rfi_id", "subject", "assigned_to", "priority",
                "date_required", "days_overdue"]]
      .to_string(index=False, formatters={"date_required": lambda d: f"{d:%Y-%m-%d}"}))
print("\nPast-due RFIs by who must answer:")
print(past_due_by_assignee.to_string())

# ---------------------------------------------------------------------------
# Question 3: RFIs submitted each month
# ---------------------------------------------------------------------------
section("QUESTION 3 - RFIs submitted per month (Void excluded)")

# Turn each submit date into its month, e.g. 2026-03-14 -> 2026-03.
rfis["month"] = rfis["date_submitted"].dt.to_period("M")
monthly = rfis.groupby("month").size()

# Fill in any month with zero RFIs so gaps are visible.
all_months = pd.period_range(monthly.index.min(), monthly.index.max(), freq="M")
monthly = monthly.reindex(all_months, fill_value=0).rename("rfis_submitted").to_frame()

# Flag partial months: the project starts mid-November 2025 (NTP Nov 3) and the
# export stops on 2026-10-30, so the first and last months are incomplete.
monthly["note"] = ""
monthly.loc[monthly.index[0], "note"] = "partial month (NTP 2025-11-03)"
monthly.loc[monthly.index[-1], "note"] = f"partial month (data through {AS_OF:%Y-%m-%d})"
monthly.index = monthly.index.astype(str)
monthly.index.name = "month"
monthly.to_csv(OUTPUT_DIR / "rfis_per_month.csv")

print(monthly.to_string())
print(f"\nTotal: {monthly['rfis_submitted'].sum()}   "
      f"Average per month: {monthly['rfis_submitted'].mean():.1f}   "
      f"Busiest: {monthly['rfis_submitted'].idxmax()} "
      f"({monthly['rfis_submitted'].max()})")

# ---------------------------------------------------------------------------
section("Files saved in outputs/")
for f in sorted(OUTPUT_DIR.glob("*")):
    if not f.name.startswith("dup_"):
        print(f"  {f}")
