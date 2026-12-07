"""Build the capstone's two-page PDF report from the clean data and charts."""

from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer


ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "clean_data.csv"
CHART_DIR = ROOT / "charts"
PDF_FILE = ROOT / "capstone_finance_report.pdf"


def money(value: float) -> str:
    return f"${value:,.2f}"


def percent(value: float) -> str:
    return f"{value:.1%}"


def build_report() -> None:
    df = pd.read_csv(DATA_FILE)

    industry = (
        df.assign(is_default=df["loan_status"].eq("Default"))
        .groupby("industry")
        .agg(loans=("loan_id", "size"), default_rate=("is_default", "mean"))
        .sort_values("default_rate", ascending=False)
    )
    highest_industry = industry.index[0]
    lowest_industry = industry.index[-1]
    highest_rate = industry.iloc[0]["default_rate"]
    lowest_rate = industry.iloc[-1]["default_rate"]
    rate_gap = highest_rate - lowest_rate

    known = df[df["region"] != "Unknown"]
    region = (
        known.groupby("region")
        .agg(loans=("loan_id", "size"), total_profit=("profit", "sum"), average_profit=("profit", "mean"))
        .sort_values("total_profit", ascending=False)
    )
    best_region = region.index[0]
    best_region_profit = region.iloc[0]["total_profit"]
    worst_region = region.index[-1]
    worst_region_profit = region.iloc[-1]["total_profit"]
    unknown_count = int((df["region"] == "Unknown").sum())

    dated = df.dropna(subset=["application_date"]).copy()
    dated["application_date"] = pd.to_datetime(dated["application_date"])
    monthly = dated.groupby(dated["application_date"].dt.to_period("M")).size()
    peak_month = pd.Period(monthly.idxmax(), freq="M").strftime("%B %Y")
    low_month = pd.Period(monthly.idxmin(), freq="M").strftime("%B %Y")
    peak_loans = int(monthly.max())
    low_loans = int(monthly.min())
    peak_vs_low = peak_loans / low_loans - 1

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], alignment=TA_CENTER, fontSize=17, leading=21, textColor=colors.HexColor("#233B50"), spaceAfter=8))
    styles.add(ParagraphStyle(name="Question", parent=styles["Heading2"], fontSize=11, leading=14, textColor=colors.HexColor("#233B50"), spaceBefore=5, spaceAfter=4))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=8.8, leading=11, spaceAfter=4))
    styles.add(ParagraphStyle(name="Finding", parent=styles["BodyText"], fontSize=9.2, leading=12, spaceAfter=4))

    doc = SimpleDocTemplate(
        str(PDF_FILE),
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
        title="ISM2411 Capstone - Small-Business Loan Portfolio Analysis",
        author="Edson Orians",
    )

    story = [
        Paragraph("ISM2411 Capstone - Small-Business Loan Portfolio Analysis", styles["ReportTitle"]),
        Paragraph("Author: Edson Orians &nbsp;&nbsp; Dataset: Small-Business Loan Portfolio", styles["BodySmall"]),
        Paragraph("<b>Business questions</b>: Which industries have the highest default rates? Which known Florida region generated the highest total profit? Did application volume show a seasonal pattern across 2025?", styles["BodySmall"]),
        Paragraph("<b>Cleaning summary.</b> The analysis began with 5,000 rows and retained 4,960 after removing 40 exact duplicates. Currency text was converted to numbers, invalid dates were kept as missing, category spelling was standardized, missing regions were labeled Unknown, missing credit scores were median-filled with a flag, and three impossible employee placeholders were set to missing. Negative profit was retained because it represents loan loss.", styles["BodySmall"]),
        Spacer(1, 3),
        Paragraph("1. Industry default risk", styles["Question"]),
        Paragraph(f"<b>Finding.</b> {highest_industry} had the highest default rate at {percent(highest_rate)} across {int(industry.iloc[0]['loans']):,} loans, compared with {percent(lowest_rate)} for {lowest_industry}. The gap was {rate_gap * 100:.1f} percentage points.", styles["Finding"]),
        Paragraph("<b>Business implication.</b> The portfolio should not use one uniform risk approach across industries. Leadership should review underwriting, pricing, and monitoring for the highest-default industry and compare those controls with the lowest-default industries.", styles["Finding"]),
        Image(str(CHART_DIR / "question_1_industry_default_rate.png"), width=6.65 * inch, height=2.65 * inch),
        Spacer(1, 4),
        Paragraph("2. Profit by known Florida region", styles["Question"]),
        Paragraph(f"<b>Finding.</b> {best_region} generated the highest total profit at {money(best_region_profit)} across {int(region.iloc[0]['loans']):,} loans. {worst_region} generated the lowest total profit at {money(worst_region_profit)}. The {unknown_count} records with missing region were excluded from the regional comparison and remain visible in the audit output.", styles["Finding"]),
        Paragraph("<b>Business implication.</b> Management should compare the loan mix and pricing of the strongest region with the loss-making regions before expanding or tightening regional activity.", styles["Finding"]),
        Image(str(CHART_DIR / "question_2_region_profit.png"), width=6.65 * inch, height=2.55 * inch),
        PageBreak(),
        Paragraph("3. Monthly application volume", styles["Question"]),
        Paragraph(f"<b>Finding.</b> Application volume peaked in {peak_month} at {peak_loans:,} loans and was lowest in {low_month} at {low_loans:,} loans. The peak month had {peak_vs_low:.1%} more applications than the low month. The monthly chart uses only the {len(dated):,} records with valid application dates.", styles["Finding"]),
        Paragraph("<b>Business implication.</b> Staffing, review capacity, and outreach planning should account for changes in monthly demand. The next step should be to investigate what caused the spring and fall volume changes before treating them as a repeatable seasonal pattern.", styles["Finding"]),
        Image(str(CHART_DIR / "question_3_monthly_volume.png"), width=6.65 * inch, height=3.0 * inch),
        Spacer(1, 8),
        Paragraph("Conclusion and recommendation", styles["Question"]),
        Paragraph(f"The portfolio shows meaningful differences by industry, region, and month. The highest-default industry was {highest_industry}, while {best_region} produced the strongest total profit among known regions. Because the data also shows large changes in monthly application volume, leadership should combine risk-tiered underwriting with region-level portfolio review and capacity planning. A follow-up analysis should test whether the observed differences remain after controlling for loan amount, credit score, term, and industry mix.", styles["Finding"]),
    ]

    doc.build(story)
    print(f"Wrote {PDF_FILE}")


if __name__ == "__main__":
    build_report()
