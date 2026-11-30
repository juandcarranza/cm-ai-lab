"""
rework_rate.py
--------------
Uses "follow-up" RFIs as a rough measure of answer quality.

A FOLLOW-UP is an RFI that:
  * has the same subject as an earlier CLOSED RFI, and
  * was submitted 0 to 30 calendar days AFTER that earlier RFI was answered.

The earlier RFI is then counted as "led to a follow-up" (rework).
For each responder (assigned_to) we compare:
  * average calendar days to answer  (speed)
  * rework rate = RFIs that led to a follow-up / RFIs answered  (accuracy)

Judgment calls (agreed before building):
  1. Void RFIs are left out completely (as the earlier RFI and as the follow-up).
  2. Calendar days are used everywhere.
  3. Subjects match if they are the same after trimming spaces and ignoring
     upper/lower case (the same rule as check_duplicates.py).
  4. An RFI submitted BEFORE the earlier one was answered is NOT a follow-up
     (it is a duplicate asked while waiting, not a sign of a weak answer).
  5. Only RFIs answered on or before 2026-09-30 count toward the rework rate,
     because those are the only ones that had the full 30 days for a follow-up
     to show up before the 2026-10-30 data export.
  6. If one follow-up matches two earlier RFIs, BOTH earlier RFIs are marked.
  7. Follow-ups from a different subcontractor still count; they are flagged
     in the pair list (same_submitter = False) so you can review them.
  8. Average days to answer uses the same RFIs as the rework rate (answered by
     9/30), so speed and accuracy are measured on the same work.

The script only READS rfi_log.csv. Results are saved in outputs/.
Run it with:   python rework_rate.py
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
AS_OF = pd.Timestamp("2026-10-30")          # data export date from README.md
WINDOW_DAYS = 30                            # follow-up window after the answer
# Last answer date that still had a full 30-day window before the export:
LAST_ELIGIBLE_ANSWER = AS_OF - pd.Timedelta(days=WINDOW_DAYS)   # 2026-09-30
OUTPUT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Step 1: Load the log and prepare the columns
# ---------------------------------------------------------------------------
df = pd.read_csv(INPUT_FILE, dtype=str)
df["date_submitted"] = pd.to_datetime(df["date_submitted"])
df["date_answered"] = pd.to_datetime(df["date_answered"])   # blank -> NaT (no date)

# Cleaned subject used for matching: trim, squeeze double spaces, lower case.
df["subject_clean"] = (
    df["subject"].str.strip().str.replace(r"\s+", " ", regex=True).str.lower()
)

# Leave Void RFIs out of everything.
active = df[df["status"] != "Void"].copy()
closed = active[active["status"] == "Closed"].copy()

# Days to answer = answer date minus submitted date (calendar days).
closed["days_to_answer"] = (closed["date_answered"] - closed["date_submitted"]).dt.days

print(f"Loaded {len(df)} RFIs; {len(df) - len(active)} Void left out; "
      f"{len(closed)} Closed, {len(active) - len(closed)} Open.")

# ---------------------------------------------------------------------------
# Step 2: Find follow-up pairs
# ---------------------------------------------------------------------------
# Pair every CLOSED RFI ("earlier") with every non-Void RFI ("later") that has
# the same cleaned subject. A merge works like a VLOOKUP that returns ALL matches.
cols = ["rfi_id", "subject", "subject_clean", "assigned_to", "submitted_by",
        "date_submitted", "date_answered", "status"]
pairs = closed[cols].merge(active[cols], on="subject_clean",
                           suffixes=("_earlier", "_later"))
pairs = pairs[pairs["rfi_id_earlier"] != pairs["rfi_id_later"]]   # not itself

# Gap = later RFI's submit date minus the earlier RFI's ANSWER date.
pairs["days_after_answer"] = (
    pairs["date_submitted_later"] - pairs["date_answered_earlier"]
).dt.days

# Keep gaps of 0 to 30 days (a negative gap means it was asked before the answer).
followups = pairs[pairs["days_after_answer"].between(0, WINDOW_DAYS)].copy()
followups["same_submitter"] = (
    followups["submitted_by_earlier"] == followups["submitted_by_later"]
)
followups["same_responder"] = (
    followups["assigned_to_earlier"] == followups["assigned_to_later"]
)
followups = followups.sort_values(["date_answered_earlier", "rfi_id_earlier",
                                   "rfi_id_later"])

# Save the pair list (dates as plain text so Excel shows them cleanly).
pair_table = followups[[
    "subject_earlier", "assigned_to_earlier",
    "rfi_id_earlier", "submitted_by_earlier", "date_answered_earlier",
    "rfi_id_later", "submitted_by_later", "date_submitted_later", "status_later",
    "days_after_answer", "same_submitter", "same_responder",
]].rename(columns={"subject_earlier": "subject", "assigned_to_earlier": "assigned_to"})
for c in ["date_answered_earlier", "date_submitted_later"]:
    pair_table[c] = pair_table[c].dt.strftime("%Y-%m-%d")
pair_table.to_csv(OUTPUT_DIR / "followup_pairs.csv", index=False)

print(f"\nFollow-up pairs found: {len(followups)} "
      f"({followups['rfi_id_earlier'].nunique()} earlier RFIs, "
      f"{followups['rfi_id_later'].nunique()} follow-up RFIs)")
print(f"  Pairs from a different subcontractor: {(~followups['same_submitter']).sum()}")
print(f"  Pairs where the responder changed:    {(~followups['same_responder']).sum()}")

# ---------------------------------------------------------------------------
# Step 3: Mark each closed RFI: did it lead to a follow-up?
# ---------------------------------------------------------------------------
reworked_ids = set(followups["rfi_id_earlier"])
closed["led_to_followup"] = closed["rfi_id"].isin(reworked_ids)
closed["full_window"] = closed["date_answered"] <= LAST_ELIGIBLE_ANSWER

# Save the RFI-level detail so any number can be traced back.
detail = closed[["rfi_id", "subject", "assigned_to", "date_submitted",
                 "date_answered", "days_to_answer", "full_window",
                 "led_to_followup"]].copy()
for c in ["date_submitted", "date_answered"]:
    detail[c] = detail[c].dt.strftime("%Y-%m-%d")
detail.sort_values("rfi_id").to_csv(OUTPUT_DIR / "rework_rfi_detail.csv", index=False)

# ---------------------------------------------------------------------------
# Step 4: Summarize by responder
# ---------------------------------------------------------------------------
eligible = closed[closed["full_window"]]

summary = eligible.groupby("assigned_to").agg(
    rfis_answered=("rfi_id", "count"),
    led_to_followup=("led_to_followup", "sum"),
    avg_days_to_answer=("days_to_answer", "mean"),
    median_days_to_answer=("days_to_answer", "median"),
)
summary["rework_rate_pct"] = summary["led_to_followup"] / summary["rfis_answered"] * 100
# Also show the total closed (including the 18 answered after 9/30) for reference.
summary["total_closed_incl_after_9_30"] = closed.groupby("assigned_to")["rfi_id"].count()
summary = summary.sort_values("avg_days_to_answer").reset_index()
summary["speed_rank"] = range(1, len(summary) + 1)                 # 1 = fastest
summary["rework_rank"] = summary["rework_rate_pct"].rank(method="min").astype(int)  # 1 = lowest rework

# Project-wide row.
total = pd.DataFrame([{
    "assigned_to": "All responders",
    "rfis_answered": len(eligible),
    "led_to_followup": int(eligible["led_to_followup"].sum()),
    "avg_days_to_answer": eligible["days_to_answer"].mean(),
    "median_days_to_answer": eligible["days_to_answer"].median(),
    "rework_rate_pct": eligible["led_to_followup"].mean() * 100,
    "total_closed_incl_after_9_30": len(closed),
}])
out = pd.concat([summary, total], ignore_index=True)
out = out[["assigned_to", "rfis_answered", "led_to_followup", "rework_rate_pct",
           "avg_days_to_answer", "median_days_to_answer", "speed_rank",
           "rework_rank", "total_closed_incl_after_9_30"]]
out["rework_rate_pct"] = out["rework_rate_pct"].round(1)
# Whole-number ranks (the "All responders" row is left blank).
out[["speed_rank", "rework_rank"]] = out[["speed_rank", "rework_rank"]].astype("Int64")
out["avg_days_to_answer"] = out["avg_days_to_answer"].round(1)
out.to_csv(OUTPUT_DIR / "rework_rate_by_assigned_to.csv", index=False)

print(f"\nRework rate by responder (RFIs answered on or before "
      f"{LAST_ELIGIBLE_ANSWER.date()}):")
print(out.to_string(index=False))

# ---------------------------------------------------------------------------
# Step 5: Chart - two side-by-side panels (speed and rework), same order
# ---------------------------------------------------------------------------
# Two different measures (days vs. percent) get two panels, not one chart
# with two y-axes, which is easy to misread.
BLUE = "#257de0"
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"

plot = summary.sort_values("avg_days_to_answer")    # fastest at top
labels = [f"{a}  (n={n})" for a, n in zip(plot["assigned_to"], plot["rfis_answered"])]
y = range(len(plot))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
fig.patch.set_facecolor("white")

panels = [
    (ax1, plot["avg_days_to_answer"], "Average calendar days to answer",
     lambda v: f"{v:.1f} d"),
    (ax2, plot["rework_rate_pct"], "Rework rate (% that led to a follow-up)",
     lambda v: f"{v:.0f}%"),
]
for ax, values, title, fmt in panels:
    ax.barh(list(y), values, color=BLUE, height=0.55)
    for yi, v in zip(y, values):                      # value label at bar end
        ax.text(v + values.max() * 0.02, yi, fmt(v), va="center",
                fontsize=10, color=TEXT)
    ax.set_title(title, fontsize=11, color=TEXT, loc="left")
    ax.set_xlim(0, values.max() * 1.2)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)

ax1.set_yticks(list(y))
ax1.set_yticklabels(labels, color=TEXT, fontsize=10)
ax1.invert_yaxis()                                     # fastest responder on top

fig.suptitle("Speed vs. rework by responder (sorted fastest to slowest)",
             x=0.01, ha="left", fontsize=13, color=TEXT)
fig.text(0.01, 0.01,
         "Closed RFIs answered by 9/30/2026 (full 30-day window), Void excluded. "
         "Follow-up = same subject, submitted 0-30 calendar days after the answer.",
         fontsize=8.5, color=MUTED)
fig.tight_layout(rect=[0, 0.04, 1, 0.93])
fig.savefig(OUTPUT_DIR / "speed_vs_rework_by_responder.png", dpi=150)
plt.close(fig)

print("\nSaved:")
for name in ["rework_rate_by_assigned_to.csv", "followup_pairs.csv",
             "rework_rfi_detail.csv", "speed_vs_rework_by_responder.png"]:
    print(f"  {OUTPUT_DIR / name}")
