# ISM2411 Capstone - Small-Business Loan Portfolio Analysis

[![Capstone video](https://img.youtube.com/vi/8UPQWqCk7tU/0.jpg)](https://youtu.be/8UPQWqCk7tU)

## Project Overview

This project analyzes 5,000 small-business loan records from a Florida community bank. The analysis cleans the data, studies industry default risk, compares regional profitability, and examines monthly loan application volume.

## Business Questions

1. Which industries have the highest default rates, and how much do they differ from the lowest-risk industries?
2. Which known Florida region generated the highest total profit after cleaning?
3. Did loan application volume show a seasonal pattern across 2025?

## How to Run the Project

1. Install the required packages:

   `python -m pip install -r requirements.txt`

2. Make sure `capstone_finance.csv` is inside the `data` folder.
3. Run the analysis:

   `python capstone_finance.py`

4. Generate the PDF report:

   `python build_report.py`

The script creates cleaned data, an audit file, three charts, and the final PDF report.

## Main Findings

- Restaurants had the highest default rate at 19.8%, compared with 5.0% for Healthcare.
- Tampa Bay generated the highest total profit at $322,082.05.
- Central Florida had the lowest known-region total profit at -$710,411.50.
- Loan applications peaked in March 2025 with 604 loans and were lowest in December with 294 loans.

## Data Cleaning

The analysis removed 40 exact duplicate rows, converted currency text into numeric values, handled invalid dates, corrected industry spelling errors, labeled missing regions as Unknown, filled missing credit scores with the median, and converted impossible employee values of 9999 to missing. Negative profit was retained because it represented real loan losses.

## Project Files

- `capstone_finance.py` - Main analysis script
- `build_report.py` - PDF report generator
- `capstone_finance_report.pdf` - Written report
- `charts/` - Saved PNG charts
- `data/` - Raw data, clean data, and data-quality audit
- `requirements.txt` - Required Python packages
- `PRESENTATION_NOTES.md` - Video script and recording plan

## AI Disclosure

I used ChatGPT to help select business questions, write and debug Python code, generate charts, organize the README and report, and prepare presentation notes. I reviewed the results and am responsible for the final submission.
