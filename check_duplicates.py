"""
check_duplicates.py
-------------------
Checks the RFI log (rfi_log.csv) for three kinds of duplicates:

  1. Duplicate RFI numbers  - the same rfi_id appears on more than one row.
  2. Exact copy rows        - two rows are identical in every column.
     (Bonus: rows identical in every column EXCEPT the RFI number, which
      would mean the same RFI was logged twice under two numbers.)
  3. Possible duplicate questions - two RFIs with the same subject that were
     submitted within 14 calendar days of each other.

The script only READS rfi_log.csv. It never changes it.
Results are saved as CSV files in the outputs/ folder.

Run it with:   python check_duplicates.py
"""

from pathlib import Path   # helps build file paths that work on any computer

import pandas as pd        # pandas = the Python library for working with tables

# ---------------------------------------------------------------------------
# Settings (change these if you want a different rule)
# ---------------------------------------------------------------------------
INPUT_FILE = Path("rfi_log.csv")
OUTPUT_DIR = Path("outputs")
WINDOW_DAYS = 14   # "within 14 days" = a gap of 0 to 14 CALENDAR days (inclusive)

# Make the outputs/ folder if it does not exist yet.
OUTPUT_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Step 0: Load the RFI log
# ---------------------------------------------------------------------------
# dtype=str reads every cell as plain text, so nothing gets silently changed
# (for example, "007" stays "007"). We convert the dates ourselves below.
df = pd.read_csv(INPUT_FILE, dtype=str)
print(f"Loaded {len(df)} rows and {len(df.columns)} columns from {INPUT_FILE}\n")

# ---------------------------------------------------------------------------
# Check 1: RFI numbers that appear more than once
# ---------------------------------------------------------------------------
# Clean the RFI number before comparing: remove spaces at the start/end and
# make it upper case, so "rfi-005 " and "RFI-005" count as the same number.
df["rfi_id_clean"] = df["rfi_id"].str.strip().str.upper()

# keep=False marks EVERY row in a duplicate group (not just the 2nd, 3rd, ...).
dup_id_rows = df[df["rfi_id_clean"].duplicated(keep=False)]
dup_id_rows = dup_id_rows.sort_values("rfi_id_clean")

print("CHECK 1 - RFI numbers used more than once")
print(f"  Unique RFI numbers: {df['rfi_id_clean'].nunique()} of {len(df)} rows")
if dup_id_rows.empty:
    print("  Result: none found. Every RFI number appears exactly once.\n")
else:
    print(f"  Result: {dup_id_rows['rfi_id_clean'].nunique()} RFI number(s) repeated:")
    print(dup_id_rows[["rfi_id", "date_submitted", "subject", "status"]].to_string(index=False))
    print()
dup_id_rows.drop(columns="rfi_id_clean").to_csv(OUTPUT_DIR / "dup_1_rfi_numbers.csv", index=False)

# ---------------------------------------------------------------------------
# Check 2: Rows that are exact copies
# ---------------------------------------------------------------------------
original_columns = [c for c in df.columns if c != "rfi_id_clean"]

# 2a. Identical in ALL 12 original columns.
exact_copies = df[df.duplicated(subset=original_columns, keep=False)]

# 2b. Identical in every column EXCEPT rfi_id (same RFI entered twice
#     under two different numbers).
cols_without_id = [c for c in original_columns if c != "rfi_id"]
copies_except_id = df[df.duplicated(subset=cols_without_id, keep=False)]

print("CHECK 2 - Rows that are exact copies")
if exact_copies.empty:
    print("  2a. Identical in all 12 columns: none found.")
else:
    print(f"  2a. Identical in all 12 columns: {len(exact_copies)} rows")
    print(exact_copies[original_columns].to_string(index=False))
if copies_except_id.empty:
    print("  2b. Identical in every column except the RFI number: none found.\n")
else:
    print(f"  2b. Identical except the RFI number: {len(copies_except_id)} rows")
    print(copies_except_id[original_columns].to_string(index=False))
    print()
exact_copies[original_columns].to_csv(OUTPUT_DIR / "dup_2_exact_copies.csv", index=False)

# ---------------------------------------------------------------------------
# Check 3: Same subject, submitted within 14 days of each other
# ---------------------------------------------------------------------------
# Turn the date text into real dates so we can subtract them.
df["date_submitted_dt"] = pd.to_datetime(df["date_submitted"])

# Clean the subject: trim spaces, squeeze double spaces, ignore upper/lower case.
df["subject_clean"] = (
    df["subject"].str.strip().str.replace(r"\s+", " ", regex=True).str.lower()
)

# Pair every RFI with every OTHER RFI that has the same cleaned subject.
# A "merge" is like a VLOOKUP that returns ALL matches instead of just the first.
keep_cols = ["rfi_id", "date_submitted_dt", "subject", "subject_clean",
             "discipline", "submitted_by", "status"]
left = df[keep_cols]
right = df[keep_cols]
pairs = left.merge(right, on="subject_clean", suffixes=("_first", "_second"))

# Keep each pair once, in date order: the "first" RFI must be the earlier one.
# (If two RFIs share a date, the lower RFI number is treated as first.)
pairs = pairs[
    (pairs["date_submitted_dt_first"] < pairs["date_submitted_dt_second"])
    | (
        (pairs["date_submitted_dt_first"] == pairs["date_submitted_dt_second"])
        & (pairs["rfi_id_first"] < pairs["rfi_id_second"])
    )
].copy()

# Days between the two submissions (calendar days).
pairs["days_apart"] = (
    pairs["date_submitted_dt_second"] - pairs["date_submitted_dt_first"]
).dt.days

# Keep only pairs that are 14 days apart or less.
close_pairs = pairs[pairs["days_apart"] <= WINDOW_DAYS].copy()

# Tidy columns for the report.
close_pairs["date_first"] = close_pairs["date_submitted_dt_first"].dt.strftime("%Y-%m-%d")
close_pairs["date_second"] = close_pairs["date_submitted_dt_second"].dt.strftime("%Y-%m-%d")
close_pairs["same_submitter"] = close_pairs["submitted_by_first"] == close_pairs["submitted_by_second"]
report = close_pairs[[
    "subject_first", "rfi_id_first", "date_first", "status_first",
    "rfi_id_second", "date_second", "status_second",
    "days_apart", "submitted_by_first", "submitted_by_second", "same_submitter",
]].rename(columns={"subject_first": "subject"})
report = report.sort_values(["date_first", "rfi_id_first", "rfi_id_second"])

print(f"CHECK 3 - Same subject submitted within {WINDOW_DAYS} calendar days")
print(f"  Subjects used on more than one RFI: "
      f"{(df['subject_clean'].value_counts() > 1).sum()}")
print(f"  Same-subject pairs (any gap): {len(pairs)}")
print(f"  Pairs within {WINDOW_DAYS} days: {len(report)}\n")
if not report.empty:
    print(report[["subject", "rfi_id_first", "date_first", "status_first",
                  "rfi_id_second", "date_second", "status_second",
                  "days_apart", "same_submitter"]].to_string(index=False))
report.to_csv(OUTPUT_DIR / "dup_3_possible_duplicate_questions.csv", index=False)

# How do the Void RFIs relate to check 3? (Void can mean "duplicate".)
flagged_ids = set(report["rfi_id_first"]) | set(report["rfi_id_second"])
void_ids = set(df.loc[df["status"] == "Void", "rfi_id"])
print(f"\n  Void RFIs in the log: {len(void_ids)}")
print(f"  Void RFIs that appear in a flagged pair: "
      f"{sorted(void_ids & flagged_ids) or 'none'}")

print("\nSaved results to:")
for name in ["dup_1_rfi_numbers.csv", "dup_2_exact_copies.csv",
             "dup_3_possible_duplicate_questions.csv"]:
    print(f"  {OUTPUT_DIR / name}")
