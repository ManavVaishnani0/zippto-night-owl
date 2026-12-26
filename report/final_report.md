# ZIPPTO NIGHT OWL
## Business Analytics Project — Final Report

**Analysis period:** 16 weeks  
**Night delivery window:** 12:00 AM–4:00 AM IST  
**Night service launch:** 28 September 2026  
**Cities:** Bengaluru, Mumbai, Gurugram and Hyderabad

---

# 1. Executive Summary

Zippto introduced midnight–4 AM grocery delivery across four cities and tested a free-delivery promotion using a randomized customer experiment.

The analysis identifies meaningful night-time demand and repeat usage. However, night operations are currently loss-making after including fixed store costs.

Key findings:

- 316,981 delivered orders remained after cleaning across the full dataset.
- Night orders represented 16.89% of delivered orders since launch.
- Night repeat rate was 85.72%.
- Night contribution margin was approximately **−₹24.36 per order**, compared with **+₹94.88 during the day**.
- Hyderabad had the most negative night contribution per order at approximately −₹54.67.
- Free delivery increased night orders per assigned customer by 14.79%, but reduced overall variable contribution per assigned customer.

**Recommendation:** Do not roll out free delivery across all night operations yet. Continue with a targeted pilot and focus on improving night-time unit economics.

# 2. Business Context and Definitions

Zippto launched a midnight–4 AM delivery service in four cities. A randomized experiment assigned approximately half of eligible customers to free delivery and the other half to the control group.

Definitions used:

- **Night order:** Order placed from 00:00 to before 04:00 IST.
- **Day order:** Order outside the night window.
- **Since launch:** Orders placed on or after 28 September 2026, 00:00 IST.
- **AOV:** Gross merchandise value divided by delivered orders.
- **On-time delivery:** Delivered within the promised delivery time.
- **Night repeat rate:** Percentage of customers with at least one night order who placed two or more night orders.
- **Net GMV:** Delivered GMV minus linked refund GMV.

# 3. Data Quality and Cleaning Audit (M1)

The raw orders dataset contained 340,249 rows.

## 3.1 Cleaning issues and treatment

| Data issue | Finding | Treatment |
|---|---|---|
| Exact duplicate rows | 2,155 after normalization | Removed through order-level deduplication |
| Repeated order IDs | 3,702 rows beyond first occurrence | Retained one record per order |
| Conflicting duplicate IDs | 0 | No conflict-resolution cases required |
| City spelling variations | Multiple spellings and abbreviations | Standardized to four city names |
| Mixed timestamps | 102,224 UTC-marked and 238,025 IST-naive rows | Converted to consistent IST timestamps |
| Refund records | 10,005 negative-GMV refund records | Matched to original delivered orders |
| Test orders | 917 before deduplication; 900 after | Excluded from analysis |
| Missing delivered duration | 18,921 raw records | Not treated as zero; post-launch delivered records had complete duration coverage |
| Missing promo codes | 280,899 | Retained as missing because orders without promotions are valid |

## 3.2 City standardization

City names were standardized into:

- Bengaluru
- Mumbai
- Gurugram
- Hyderabad

For example, Bangalore and BLR were standardized to Bengaluru; Bombay and mumbai to Mumbai; Gurgaon to Gurugram; and Hyd to Hyderabad.

## 3.3 Timestamp standardization

The timestamp source was interpreted as follows:

- Timestamps ending in Z were treated as UTC and converted to IST.
- Naive timestamps from the legacy source were treated as IST and localized accordingly.

This assumption was based on the source-system timestamp convention and should be confirmed with the data owner.

**Important counts:**

- UTC-marked rows converted: 102,224
- IST-naive rows retained in IST: 238,025
- Duplicate rows removed: 3,702
- Test orders removed after deduplication: 900
- Final cleaned records: 335,647
- Final delivered orders across all 16 weeks: **316,981**

The 2,155 exact duplicate rows are included within the 3,702 repeated order ID rows; they must not be added again when calculating total removals.

## 3.4 Refund validation

All 10,005 refund records had negative GMV. Each refund was matched to an original delivered order using the original order ID after removing the refund suffix.

- Refund records: 10,005
- Negative refund GMV records: 10,005
- Unmatched refunds: 0

Refunds were attributed to the original order's customer, city and order date.

# 4. Answers to the 12 Business Questions (M3)

## Q1. How many delivered orders remain after cleaning across all 16 weeks?

**316,981 delivered orders.**

## Q2. What is net GMV by city since launch?

| Rank | City | Net GMV |
|---:|---|---:|
| 1 | Bengaluru | ₹32,123,771.74 |
| 2 | Mumbai | ₹29,164,027.49 |
| 3 | Gurugram | ₹17,017,372.66 |
| 4 | Hyderabad | ₹16,815,852.52 |

Net GMV is calculated as delivered GMV minus refunds linked to delivered orders.

## Q3. What share of delivered orders since launch were placed at night?

**16.89%**

## Q4. What is AOV for night versus day?

| Period | Delivered orders | GMV | AOV |
|---|---:|---:|---:|
| Day | 144,383 | ₹83,063,651.18 | ₹575.30 |
| Night | 29,343 | ₹13,940,154.26 | ₹475.08 |

Night AOV was lower than day AOV.

## Q5. What percentage of night versus day orders were delivered on time?

| Period | On-time orders | On-time rate |
|---|---:|---:|
| Day | 96,136 | 66.58% |
| Night | 23,566 | 80.31% |

Night orders had a higher on-time rate in the analyzed period.

## Q6. What is contribution margin per order for night versus day?

Contribution was calculated using:

**Contribution = 22% × (GMV − discount + refund GMV) + delivery fee − rider cost − packaging cost − applicable night store cost.**

Packaging cost was ₹7 per order. Night store cost was ₹2,300 per night-enabled store per calendar night.

| Period | Orders | Contribution before fixed store cost | Fixed store cost | Total contribution | Contribution per order |
|---|---:|---:|---:|---:|---:|
| Day | 144,383 | ₹13,699,480 | ₹0 | ₹13,699,480 | ₹94.88 |
| Night | 29,343 | ₹1,345,907 | ₹2,060,800 | −₹714,893 | −₹24.36 |

The night fixed-cost audit covered 16 night-enabled stores across 56 nights, or 896 store-nights. Total fixed cost was ₹2,060,800.

There were zero store-nights without orders in the audited period.

## Q7. Which city has the most negative contribution margin per night order?

**Hyderabad**, at approximately **−₹54.67 per night order**.

| City | Night orders | Total night contribution | Contribution per order |
|---|---:|---:|---:|
| Hyderabad | 5,061 | −₹276,700 | −₹54.67 |
| Gurugram | 5,239 | −₹280,222 | −₹53.49 |
| Mumbai | 8,973 | −₹110,718 | −₹12.34 |
| Bengaluru | 10,070 | −₹47,253 | −₹4.69 |

## Q8. What is the night repeat rate?

**85.72%**

Of 8,968 customers who placed at least one night order since launch, 85.72% placed two or more night orders.

## Q9. What is the refund rate for night versus day?

Refund rate is calculated as linked refunded GMV divided by delivered GMV.

| Period | Refund rate |
|---|---:|
| Day | 1.81% |
| Night | 2.72% |

Night orders had a higher refund rate.

## Q10. How many duplicate order rows were removed?

**3,702 repeated order ID rows were removed.**

This includes the 2,155 exact duplicate rows identified after normalization.

## Q11. How many raw rows contained UTC timestamps?

**102,224 rows** had timestamps marked with a trailing Z and were converted from UTC to IST.

The remaining 238,025 naive timestamps were treated as IST based on the source-system convention.

## Q12. What was the impact of free delivery in the experiment?

The experiment contained 42,000 assigned customers:

- Control: 20,902
- Free delivery: 21,098

All assigned customers were retained in the intention-to-treat analysis, including customers who placed no orders.

### Night-specific results

| Metric | Control | Free delivery |
|---|---:|---:|
| Assigned customers | 20,902 | 21,098 |
| Night orders | 13,324 | 15,438 |
| Night orders per assigned customer | 0.6375 | 0.7317 |
| Customers with night orders | 4,417 | 4,526 |

Night orders per assigned customer increased by **14.79%**.

The difference was approximately 0.0943 night orders per assigned customer, with a 95% confidence interval of 0.0652 to 0.1234 and p-value of approximately 2.23 × 10⁻¹⁰.

### Overall experiment results

| Metric | Result |
|---|---|
| Conversion lift | +0.04% relative; not statistically significant |
| Orders per assigned user | +3.13%; statistically significant |
| AOV lift | +0.07%; not statistically significant |
| Variable contribution per assigned user | −2.09%; statistically significant decline |

Additional results:

- Orders per assigned user: 4.1857 treatment versus 4.0588 control.
- AOV: ₹558.85 treatment versus ₹558.44 control.
- Variable contribution per assigned user: ₹353.81 treatment versus ₹361.38 control.
- Variable contribution difference: −₹7.56 per assigned user; 95% confidence interval approximately −₹13.74 to −₹1.39; p = 0.0164.
- Conversion difference: +0.036 percentage points; 95% confidence interval approximately −0.551 to +0.623 percentage points; p = 0.9034.
- AOV difference: approximately ₹0.41; 95% confidence interval approximately −₹2.11 to +₹2.94; p = 0.7487.

The weekly night-order lift declined over the eight observed weeks, from approximately 40.08% in the first week to approximately zero in the eighth week. This suggests possible novelty decay, but does not prove it.

**Experiment conclusion:** Free delivery increased night-order frequency, but did not produce a statistically significant conversion or AOV improvement. Overall variable contribution per assigned customer declined. The promotion should not be rolled out universally without further testing.

# 5. Contribution Margin Analysis (M2)

The fully loaded night contribution is negative because fixed night store costs outweigh the contribution generated before those costs.

The city comparison shows that Hyderabad and Gurugram have the weakest night contribution per order.

Day and night contribution must be interpreted separately from experiment variable contribution: experiment variable contribution excludes fixed night store overhead, while the fully loaded operational contribution includes it.

The analysis also compares contribution across city and hour bands. Day and late-hour contribution per order remained positive across the four cities, while night contribution was negative in every city after fixed store costs.

# 6. Experiment Methodology and Limitations (M4)

## 6.1 Assignment and analysis approach

The experiment assignment table contained 42,000 unique customers, with no duplicate assignment rows and no missing assignment dates.

The group split was approximately 50/50. All assigned customers matched to the customer records, and all 40,334 unique delivered-order customers matched to an assigned customer.

The analysis used an intention-to-treat approach: customers were analyzed according to their assigned group, including non-converters.

## 6.2 Randomization checks

The near-even group allocation is consistent with a balanced experiment. However, allocation counts alone do not establish successful randomization or baseline balance.

A complete randomization audit should compare pre-experiment customer characteristics and pre-period behavior between groups where those data are available.

## 6.3 Statistical interpretation

The night-order frequency difference and the decline in variable contribution per assigned customer were statistically significant under the tests performed.

Conversion and AOV differences were not statistically significant.

Statistical significance does not establish that the promotion is commercially worthwhile. Fully loaded operational economics must also be considered.

## 6.4 Novelty and duration

Weekly night-order lift declined across the eight observed weeks. The final week's lift was approximately zero.

This may indicate that the promotion's early impact weakened over time. A longer observation period is needed before concluding that the effect has permanently disappeared.

# 7. Dashboard (M5)

A Streamlit dashboard was developed to explore operational performance and experiment results.

The dashboard includes:

- Delivered orders
- GMV and AOV
- Night order share
- On-time delivery
- Night repeat rate
- Contribution margin
- City and hour-band comparisons
- Experiment performance

Available filters include city, hour band, week and experiment group.

The dashboard's headline KPI values were checked against the audited analysis outputs.

The dashboard application is located in `dashboard/app.py`.

# 8. CFO Decision Memo (M6)

## Recommendation

**Do not roll out free delivery across all night operations yet.** Continue with a controlled, targeted pilot while improving night-time unit economics.

### Three key findings

1. Night orders account for 16.89% of delivered orders since launch, and night repeat rate is 85.72%.
2. Fully loaded night contribution is −₹24.36 per order, compared with +₹94.88 during the day.
3. Free delivery increased night orders per assigned customer by 14.79%, but overall variable contribution per assigned customer declined by approximately 2.09%.

### Key risks

- Night fixed store costs make current operations loss-making.
- Hyderabad has the weakest night contribution per order.
- Night refund rate is higher than day refund rate.
- Weekly promotion lift declined and may reflect novelty decay.
- Higher order frequency does not automatically mean higher profitability.

### Proposed actions

- Avoid a blanket free-delivery rollout.
- Investigate Hyderabad's night-time cost structure.
- Test targeted promotions with explicit contribution-margin thresholds.
- Monitor weekly repeat behavior, refunds, delivery performance and fully loaded contribution.
- Reassess expansion after a further controlled pilot.

**CFO conclusion:** Night-time demand is promising, but current economics do not support unrestricted expansion or a blanket free-delivery subsidy.

# 9. AI Usage and Judgment (M7)

AI tools assisted with data-cleaning workflow planning, Python/Pandas code development, debugging, contribution-margin analysis, experiment interpretation, dashboard development and report organization.

The following were independently checked against the dataset and analysis outputs:

- Duplicate identification and removal.
- City-name standardization.
- UTC and IST timestamp handling.
- Refund matching to original delivered orders.
- Delivered-order counts and GMV.
- Night versus day segmentation.
- Rider and fixed night-store costs.
- Experiment assignment counts and denominators.
- Dashboard KPI values.

One implementation issue arose during dashboard development: overlapping refund column names during a merge could have caused refund amounts to be excluded from contribution calculations. This needed correction and verification against the linked refund data before trusting the result.

AI was used as an analytical assistant, not as the source of truth. Assumptions and limitations were documented, and important calculations were checked against underlying data.

# 10. Files and Reproducibility

The project includes:

- `src/` — Python scripts for data inspection, cleaning and analysis.
- `Data/cleaned/` — cleaned analytical datasets.
- `Data/analysis/` — analysis outputs and audit tables.
- `dashboard/app.py` — Streamlit dashboard.
- `report/cfo_decision_memo.md` — CFO memo.
- `report/ai_judgment.md` — AI usage and verification notes.
- `report/final_report.md` — this report.

The original dataset and intermediate analysis outputs should be kept private unless their distribution terms explicitly permit public sharing. Do not publish customer-level personal data.

---

**End of Report**