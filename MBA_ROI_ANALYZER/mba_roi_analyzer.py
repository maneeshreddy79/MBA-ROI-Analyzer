import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")  # save charts without needing a display window
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent
DATA_FILE = BASE / "data" / "mba_colleges.csv"
OUT = BASE / "outputs"
OUT.mkdir(exist_ok=True)

# ---------- User inputs (command-line options with defaults) ----------
parser = argparse.ArgumentParser(description="MBA ROI Analyzer")
parser.add_argument("--current-salary", type=float, default=8.0,
                    help="Your current salary in LPA (default: 8)")
parser.add_argument("--growth", type=float, default=8.0,
                    help="Expected annual salary growth in percent (default: 8)")
args = parser.parse_args()
current_salary = args.current_salary
annual_growth = args.growth

# ---------- Load and validate ----------
df = pd.read_csv(DATA_FILE)
print("\n===== DATA CHECKS =====")
print("Colleges:", len(df))
print("Missing values:", int(df.isna().sum().sum()))
print("Duplicate college names:", int(df["College"].duplicated().sum()))
assert (df["Fees_Lakhs"] > 0).all(), "Fees must be positive"


def future_salary(salary, growth_rate, years):
    return salary * ((1 + growth_rate / 100) ** years)


salary_after_5_years = future_salary(current_salary, annual_growth, 5)
print(f"\nProjected salary after 5 years without MBA: {salary_after_5_years:.2f} LPA")

# ---------- ROI and payback ----------
df["Salary_Increment"] = df["Average_Package_LPA"] - current_salary
df["ROI_Percent"] = (df["Salary_Increment"] / df["Fees_Lakhs"] * 100).round(2)
# Payback is only meaningful when the package beats the current salary.
# Otherwise it is left blank (NaN) instead of 0, so it can never rank as "best".
df["Payback_Years"] = np.where(
    df["Salary_Increment"] > 0,
    df["Fees_Lakhs"] / df["Salary_Increment"],
    np.nan,
).round(2)

print("\n===== MBA ROI ANALYSIS =====\n")
print(df)
df.to_csv(OUT / "mba_roi_results.csv", index=False)
print("\nResults saved.")

# ---------- Outlier check (IQR rule) ----------
q1, q3 = df["ROI_Percent"].quantile([0.25, 0.75])
upper = q3 + 1.5 * (q3 - q1)
outliers = df[df["ROI_Percent"] > upper]
print("\nROI outliers (above Q3 + 1.5 x IQR):", outliers["College"].tolist())

# ---------- Tier summary ----------
tier = (
    df.groupby("MBA_Tier")
    .agg(
        Colleges=("College", "size"),
        Median_ROI_Percent=("ROI_Percent", "median"),
        Median_Payback_Years=("Payback_Years", "median"),
        Avg_Fees_Lakhs=("Fees_Lakhs", "mean"),
        Avg_Package_LPA=("Average_Package_LPA", "mean"),
    )
    .round(2)
)
print("\n===== SUMMARY BY TIER =====\n")
print(tier)
tier.to_csv(OUT / "tier_summary.csv")

no_gain = df[df["Salary_Increment"] <= 0]["College"].tolist()
print("\nColleges whose package does not exceed your current salary:", no_gain)

# ---------- ROI chart ----------
df_sorted = df.sort_values("ROI_Percent", ascending=False)
plt.figure(figsize=(12, 5))
plt.bar(df_sorted["College"], df_sorted["ROI_Percent"])
plt.title("MBA ROI Comparison")
plt.xlabel("College")
plt.ylabel("ROI (%)")
plt.xticks(rotation=75, ha="right", fontsize=8)
plt.tight_layout()
plt.savefig(OUT / "roi_comparison.png")
plt.close()

# ---------- MBA vs non-MBA (illustrative) ----------
mba_salary = df["Average_Package_LPA"].mean()
mba_salary_after_5_years = future_salary(mba_salary, annual_growth, 5)
difference = mba_salary_after_5_years - salary_after_5_years
print(f"\nAverage MBA salary after 5 years (mean of all colleges): {mba_salary_after_5_years:.2f} LPA")
print(f"MBA advantage after 5 years (illustrative): {difference:.2f} LPA")

plt.figure(figsize=(6, 4))
plt.bar(["Without MBA", "With MBA"], [salary_after_5_years, mba_salary_after_5_years])
plt.title("MBA vs Non-MBA Salary After 5 Years (illustrative)")
plt.ylabel("Salary (LPA)")
plt.tight_layout()
plt.savefig(OUT / "mba_vs_non_mba.png")
plt.close()

# ---------- Rankings ----------
print("\nTop 5 colleges by ROI\n")
print(df_sorted[["College", "ROI_Percent"]].head(5).to_string(index=False))

top_payback = df.dropna(subset=["Payback_Years"]).sort_values("Payback_Years")
print("\nTop 5 colleges by payback period (shortest)\n")
print(top_payback[["College", "Payback_Years"]].head(5).to_string(index=False))

# ---------- Insights file ----------
best = df.loc[df["ROI_Percent"].idxmax()]
best_ex = df[~df["College"].isin(outliers["College"])].sort_values(
    "ROI_Percent", ascending=False).iloc[0]
lines = [
    f"Inputs: current salary {current_salary} LPA, growth {annual_growth}%",
    f"Highest ROI: {best['College']} at {best['ROI_Percent']:.2f}% (fees {best['Fees_Lakhs']} lakh)",
    f"Outliers by IQR rule: {', '.join(outliers['College']) or 'none'}",
    f"Highest ROI excluding outliers: {best_ex['College']} at {best_ex['ROI_Percent']:.2f}%",
    f"Colleges with package at or below current salary: {', '.join(no_gain) or 'none'}",
]
for t, r in tier.iterrows():
    pb = "n/a" if pd.isna(r["Median_Payback_Years"]) else f"{r['Median_Payback_Years']:.2f} yrs"
    lines.append(f"{t}: median ROI {r['Median_ROI_Percent']:.1f}%, median payback {pb} ({int(r['Colleges'])} colleges)")
(OUT / "project_insights.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\nInsights saved.")