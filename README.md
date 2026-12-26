# Zippto Night Owl
## Night-Time Delivery: Growth, Economics & Experiment Evaluation

A business analytics project evaluating Zippto's midnight–4 AM grocery delivery service across Bengaluru, Mumbai, Gurugram and Hyderabad.

## Live Dashboard

[Open the Zippto Night Owl Dashboard](https://zippto-night-owl-5hxkxjbhslkyrjzcavdwnl.streamlit.app/)

## Business Objective

Evaluate night-time demand, customer behaviour, delivery performance, unit economics and the impact of a free-delivery experiment.

The objective is to determine whether Zippto should expand its night-time delivery service and promotion.

## Key Findings

- 316,981 delivered orders after data cleaning across the full dataset.
- Night orders represented 16.89% of delivered orders since launch.
- Night repeat rate: 85.72%.
- Day contribution per order: ₹94.88.
- Fully loaded night contribution per order: −₹24.36.
- Free delivery increased night orders per assigned customer by 14.79%.
- Overall variable contribution per assigned customer declined by approximately 2.09%.

## Project Structure

- `src/` — Python data cleaning and analysis scripts.
- `dashboard/` — Interactive Streamlit dashboard.
- `report/` — Final report, CFO memo and AI judgment document.
- `requirements.txt` — Python dependencies.

The source dataset is not included in this public repository because it contains customer-level records.

## Technology Stack

Python, Pandas, NumPy, SciPy, Statsmodels, Plotly and Streamlit.

## Run the Dashboard

Install the dependencies:

```bash
pip install -r requirements.txt
```

Place the authorized dataset files in the expected local `Data/` directory, then run:

```bash
python -m streamlit run dashboard/app.py
```

## Business Recommendation

Do not introduce a blanket free-delivery promotion across all night operations yet. Continue with a targeted pilot and improve night-time contribution economics before expansion.

## Deliverables

- Final business analytics report.
- Interactive Streamlit dashboard.
- Data cleaning and analysis scripts.
- CFO decision memo.
- AI usage and verification notes.

*Competition project submission.*
