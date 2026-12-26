# AI Usage and Judgment — Zippto Night Owl Analysis

## Where AI helped

AI tools assisted with:
- Planning the data-cleaning workflow and identifying potential data-quality issues.
- Writing and debugging Python/Pandas analysis scripts.
- Structuring contribution-margin calculations.
- Interpreting experiment results, confidence intervals and statistical significance.
- Developing the Streamlit dashboard.
- Organising findings into a CFO-oriented recommendation.

## What I independently verified

I checked the following against the underlying dataset and analysis outputs:
- Duplicate order identification and removal.
- City-name standardisation.
- UTC and IST timestamp handling.
- Refund matching against original delivered orders.
- Delivered-order counts and GMV calculations.
- Night versus day order segmentation.
- Rider costs and fixed night-store costs.
- Experiment assignment counts and customer-level denominators.
- Dashboard KPI values against independently calculated results.

## An instance where AI needed correction

During dashboard development, an initial implementation risked incorrectly handling refund attribution because the refund merge could create overlapping column names. This could have caused refund amounts to be excluded from contribution calculations.

The merge logic required correction and verification against the refund-linked data before the results could be trusted.

## Final judgment

AI was used as an analytical assistant, not as the source of truth. Business conclusions were based on the cleaned dataset, calculation outputs and independent checks. Assumptions and limitations were documented rather than treating AI-generated outputs as automatically correct.