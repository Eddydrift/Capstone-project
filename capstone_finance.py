"""
ISM2411 Capstone — Small-Business Loan Portfolio Analysis
Author: Edson Orians
Date: 12/6/26

AI Disclosure: ChatGPT Codex was used to filter through the code, correct any errors, as well as making sure the data was correct and was use properly.
"""

from pathlib import Path
from typing import Callable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


# ── PROJECT PATHS ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "capstone_finance.csv"
CLEAN_FILE = ROOT / "data" / "clean_data.csv"
AUDIT_FILE = ROOT / "data" / "data_quality_audit.csv"
CHART_DIR = ROOT / "charts"


# ── SELECT YOUR THREE QUESTIONS ──────────────────────────────────────────────
# These three analyses create one chart per business question.
SELECTED_ANALYSES: list[str] = [
    "industry_default_rate",
    "region_profit",
    "monthly_volume",
]

# These questions appear in the chart titles and report.
QUESTION_TEXT: dict[str, str] = {
    "industry_default_rate": "Which industries have the highest default rates, and how much do they differ from the lowest-risk industries?",
    "region_profit": "Which known Florida region generated the highest total profit after cleaning?",
    "credit_score_status": "[Write your credit-score/status question here]",
    "term_profitability": "[Write your loan-term/profit question here]",
    "monthly_volume": "Did loan application volume show a seasonal pattern across 2025?",
}


# ── 1. LOAD ──────────────────────────────────────────────────────────────────
def load_raw_data() -> pd.DataFrame:
    """Load the raw CSV without changing the source file."""
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Could not find {DATA_FILE}. Put capstone_finance.csv in the data folder."
        )

    raw = pd.read_csv(DATA_FILE, dtype={"Loan ID": "string"})
    print("Raw shape:", raw.shape)
    print(raw.head())
    print("\nRaw missing values:")
    print(raw.isna().sum())
    return raw


def _parse_currency(series: pd.Series) -> pd.Series:
    """Convert values such as '$242,500.00' and '-$84,596.43' to floats."""
    cleaned = (
        series.astype("string")
        .str.strip()
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse mixed valid date formats and turn blanks/junk into NaT."""
    # format='mixed' lets pandas handle ISO, slash-separated, and written dates
    # in the same column while errors='coerce' prevents junk from crashing code.
    return pd.to_datetime(series.astype("string").str.strip(), errors="coerce", format="mixed")


# ── 2. CLEAN ─────────────────────────────────────────────────────────────────
def clean_data(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean the data and return both the clean frame and an audit table."""
    df = raw.copy()
    audit_rows: list[dict[str, object]] = []

    def audit(step: str, rows_affected: int, reason: str) -> None:
        audit_rows.append(
            {
                "step": step,
                "rows_affected": int(rows_affected),
                "reason": reason,
            }
        )

    # Standardize column names so the rest of the script is readable and stable.
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_", regex=False)
    audit("standardize_column_names", 0, "Creates predictable snake_case names for code.")

    # Remove exact duplicate rows because they repeat the same loan record and
    # would double-count loan volume, amount, and profit.
    duplicate_rows = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()
    audit("remove_exact_duplicates", duplicate_rows, "Prevents duplicate loan records from being counted twice.")

    # Preserve loan IDs as text because identifiers should not be treated as
    # quantities or changed by numeric formatting.
    df["loan_id"] = df["loan_id"].astype("string").str.strip()

    # Parse dates. Invalid dates remain missing so they do not silently become
    # an incorrect month or year in any time-based analysis.
    raw_date_missing = int(df["application_date"].isna().sum())
    df["application_date"] = _parse_dates(df["application_date"])
    invalid_dates = int(df["application_date"].isna().sum())
    audit("parse_application_date", invalid_dates, "Blanks and malformed dates become NaT instead of false dates.")
    if raw_date_missing:
        audit("original_blank_application_date", raw_date_missing, "These records cannot be assigned to a month without inventing a date.")

    # Convert money stored as text into numeric values so sums and averages are
    # mathematically valid. Negative profit is retained because it represents a
    # real loss on a loan, not a formatting error.
    df["loan_amount"] = _parse_currency(df["loan_amount"])
    df["profit"] = _parse_currency(df["profit"])
    audit("parse_currency_columns", int(df[["loan_amount", "profit"]].isna().any(axis=1).sum()), "Money strings become numeric amounts; legitimate negative profit is preserved.")

    # Convert numeric fields explicitly so impossible-value checks are reliable.
    numeric_columns = ["interest_rate", "term_months", "credit_score", "employees"]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    # Normalize industry spelling and spacing, then map the two remaining
    # misspellings identified by value_counts() in the raw data.
    df["industry"] = df["industry"].astype("string").str.strip().str.title()
    industry_fixes = {"Constrction": "Construction", "Resturants": "Restaurants"}
    misspellings_fixed = int(df["industry"].isin(industry_fixes).sum())
    df["industry"] = df["industry"].replace(industry_fixes)
    audit("normalize_industry", misspellings_fixed, "Standardizes case/spacing and maps known misspellings to valid industries.")

    # Keep missing regions as an explicit category so those loans are not
    # silently discarded from non-geographic analyses.
    missing_regions = int(df["region"].isna().sum())
    df["region"] = df["region"].astype("string").str.strip().fillna("Unknown")
    audit("label_missing_region", missing_regions, "Preserves loans while making missing geography visible.")

    # Credit score is used as an explanatory variable in one optional template.
    # Median imputation keeps the row available and the flag exposes the change.
    df["credit_score_was_missing"] = df["credit_score"].isna()
    missing_credit_scores = int(df["credit_score_was_missing"].sum())
    credit_median = df["credit_score"].median()
    df["credit_score"] = df["credit_score"].fillna(credit_median)
    audit("fill_missing_credit_score", missing_credit_scores, "Uses the clean-data median and preserves a flag for transparency.")

    # 9999 is an impossible employee count in this dataset and is a placeholder,
    # not a real company size. Convert it to missing instead of using it in means.
    impossible_employees = int(df["employees"].eq(9999).sum())
    df["employees_was_impossible"] = df["employees"].eq(9999)
    df.loc[df["employees_was_impossible"], "employees"] = pd.NA
    audit("replace_impossible_employee_placeholder", impossible_employees, "9999 is treated as missing rather than a real employee count.")

    # Normalize the status labels for consistent grouping.
    df["loan_status"] = df["loan_status"].astype("string").str.strip().str.title()

    # Derived fields support optional time and risk analyses without changing
    # the meaning of the original columns.
    df["application_month"] = df["application_date"].dt.to_period("M").astype("string")
    df["application_quarter"] = df["application_date"].dt.to_period("Q").astype("string")
    df["credit_score_band"] = pd.cut(
        df["credit_score"],
        bins=[0, 599, 669, 739, float("inf")],
        labels=["Below 600", "600-669", "670-739", "740+"],
        right=True,
    )

    audit("final_clean_rows", len(df), "Rows remaining after documented cleaning steps.")
    audit_table = pd.DataFrame(audit_rows)
    return df, audit_table


# ── 3. CHART HELPERS ─────────────────────────────────────────────────────────
def _save_bar_chart(
    values: pd.Series,
    title: str,
    x_label: str,
    y_label: str,
    filename: str,
    percent: bool = False,
) -> None:
    """Save a readable, labeled bar chart before closing the figure."""
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    values.plot(kind="bar", ax=ax, color="#2f6f8f", edgecolor="#1f3f52")
    ax.set_title(title, fontsize=14, pad=12)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.tick_params(axis="x", rotation=35)
    if percent:
        ax.yaxis.set_major_formatter(lambda value, _position: f"{value:.0%}")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    # Save before close; this avoids the blank PNG issue described in the rubric.
    fig.savefig(CHART_DIR / filename, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _save_line_chart(
    values: pd.Series,
    title: str,
    x_label: str,
    y_label: str,
    filename: str,
) -> None:
    """Save a labeled monthly trend chart."""
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    values.plot(kind="line", marker="o", ax=ax, color="#2f6f8f")
    ax.set_title(title, fontsize=14, pad=12)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.tick_params(axis="x", rotation=35)
    ax.grid(axis="both", alpha=0.25)
    fig.tight_layout()
    fig.savefig(CHART_DIR / filename, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── 4. OPTIONAL ANALYSIS TEMPLATES ───────────────────────────────────────────
# These are mechanical starting points. Select three, then confirm the wording
# with your instructor and write the interpretation yourself in the report.
def industry_default_rate(df: pd.DataFrame) -> pd.DataFrame:
    """Compare default rate by industry."""
    summary = (
        df.assign(is_default=df["loan_status"].eq("Default"))
        .groupby("industry", observed=False)
        .agg(loans=("loan_id", "size"), default_rate=("is_default", "mean"))
        .sort_values("default_rate", ascending=False)
    )
    print("\nIndustry default-rate table:")
    print(summary.to_string())
    _save_bar_chart(
        summary["default_rate"],
        QUESTION_TEXT["industry_default_rate"],
        "Industry",
        "Default rate",
        "question_1_industry_default_rate.png",
        percent=True,
    )
    # PRESENTATION NOTE: Show this chart only if you selected this analysis.
    # State your exact percentage from the printed table, explain what it means,
    # and give your own business recommendation.
    return summary


def region_profit(df: pd.DataFrame) -> pd.DataFrame:
    """Compare total and average profit by region."""
    # Exclude the explicit Unknown bucket from the regional comparison because
    # it is not a real geography. The audit file still records those rows.
    known_regions = df[df["region"].ne("Unknown")]
    summary = (
        known_regions.groupby("region", observed=False)
        .agg(loans=("loan_id", "size"), total_profit=("profit", "sum"), average_profit=("profit", "mean"))
        .sort_values("total_profit", ascending=False)
    )
    print("\nRegion profit table:")
    print(summary.to_string())
    unknown_profit = df.loc[df["region"].eq("Unknown"), "profit"].sum()
    print(f"Unknown-region records excluded from chart: {df['region'].eq('Unknown').sum()} loans; profit ${unknown_profit:,.2f}")
    _save_bar_chart(
        summary["total_profit"],
        QUESTION_TEXT["region_profit"],
        "Region",
        "Total profit ($)",
        "question_2_region_profit.png",
    )
    # PRESENTATION NOTE: Use the chart as visual evidence, then supply your own
    # number, interpretation, and recommendation in the report/video.
    return summary


def credit_score_status(df: pd.DataFrame) -> pd.DataFrame:
    """Compare status mix by credit-score band."""
    status_mix = pd.crosstab(df["credit_score_band"], df["loan_status"], normalize="index")
    print("\nCredit-score-band status mix:")
    print(status_mix.to_string())
    default_rates = status_mix.get("Default", pd.Series(index=status_mix.index, dtype=float))
    _save_bar_chart(
        default_rates,
        QUESTION_TEXT["credit_score_status"],
        "Credit-score band",
        "Default rate",
        "question_3_credit_score_status.png",
        percent=True,
    )
    # PRESENTATION NOTE: Describe only the relationship you can support with the
    # printed table. Add your own business action rather than copying a claim.
    return status_mix


def term_profitability(df: pd.DataFrame) -> pd.DataFrame:
    """Compare average and total profit by loan term."""
    summary = (
        df.groupby("term_months", observed=False)
        .agg(loans=("loan_id", "size"), total_profit=("profit", "sum"), average_profit=("profit", "mean"))
        .sort_index()
    )
    print("\nLoan-term profitability table:")
    print(summary.to_string())
    _save_bar_chart(
        summary["average_profit"],
        QUESTION_TEXT["term_profitability"],
        "Loan term (months)",
        "Average profit ($)",
        "question_4_term_profitability.png",
    )
    # PRESENTATION NOTE: Read one or two exact numbers from the table, then write
    # your own interpretation and recommendation.
    return summary


def monthly_volume(df: pd.DataFrame) -> pd.DataFrame:
    """Compare monthly loan count and loan amount for valid dates."""
    dated = df.dropna(subset=["application_date"]).copy()
    summary = (
        dated.groupby("application_month", observed=False)
        .agg(loans=("loan_id", "size"), total_loan_amount=("loan_amount", "sum"))
        .sort_index()
    )
    print("\nMonthly loan-volume table:")
    print(summary.to_string())
    _save_line_chart(
        summary["loans"],
        QUESTION_TEXT["monthly_volume"],
        "Application month",
        "Number of loans",
        "question_3_monthly_volume.png",
    )
    # PRESENTATION NOTE: Mention that invalid/missing dates were excluded from
    # this time analysis, then supply your own finding and next action.
    return summary


ANALYSIS_FUNCTIONS: dict[str, Callable[[pd.DataFrame], pd.DataFrame]] = {
    "industry_default_rate": industry_default_rate,
    "region_profit": region_profit,
    "credit_score_status": credit_score_status,
    "term_profitability": term_profitability,
    "monthly_volume": monthly_volume,
}


# ── 5. RUN ───────────────────────────────────────────────────────────────────
def run() -> None:
    """Run loading, cleaning, selected analyses, and output saves."""
    raw = load_raw_data()
    clean, audit_table = clean_data(raw)
    CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(CLEAN_FILE, index=False)
    audit_table.to_csv(AUDIT_FILE, index=False)
    print("\nClean shape:", clean.shape)
    print("Clean data saved to:", CLEAN_FILE)
    print("Audit saved to:", AUDIT_FILE)

    unknown = sorted(set(SELECTED_ANALYSES) - set(ANALYSIS_FUNCTIONS))
    if unknown:
        raise ValueError(f"Unknown analysis name(s): {unknown}. Choose from {sorted(ANALYSIS_FUNCTIONS)}")
    if len(SELECTED_ANALYSES) != 3 or len(set(SELECTED_ANALYSES)) != 3:
        print("\nNo final chart set was selected yet.")
        print("Choose exactly three names from:", ", ".join(sorted(ANALYSIS_FUNCTIONS)))
        print("The cleaning pipeline completed successfully; the final capstone needs your three questions.")
        return

    for analysis_name in SELECTED_ANALYSES:
        ANALYSIS_FUNCTIONS[analysis_name](clean)

    print("\nCapstone analysis complete. Check the charts folder for three PNG files.")


if __name__ == "__main__":
    run()
