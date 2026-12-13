# E-Commerce Sales, Profitability & Retention Analytics

An end-to-end data analytics project transforming raw e-commerce CSV datasets into a cleaned analytical warehouse (DuckDB), automated exploratory data analysis (EDA) & Plotly visualizations, and an interactive Streamlit dashboard.

---

## 1. Project Structure

```text
ecommerce-sales-analytics/
├── app.py                           # Streamlit dashboard
├── run_pipeline.py                  # Cleaning -> DuckDB -> EDA runner
├── requirements.txt                 # Python dependencies
├── README.md
├── src/
│   ├── __init__.py
│   ├── charts.py                    # Plotly chart builders
│   ├── config.py                    # Project paths
│   ├── data_cleaning.py             # Data cleaning and validation
│   ├── duckdb_pipeline.py           # DuckDB tables and KPI views
│   └── eda_visualizations.py        # EDA metrics and HTML chart export
├── data/
│   ├── ecommerce.duckdb             # Database used by the dashboard
│   └── cleaned/                     # Cleaned CSVs and cleaning_report.json
└── sql/
    ├── 01_create_cleaned_tables.sql
    └── 02_kpi_views.sql
```

The raw CSV files are not included. To re-run data cleaning, place `customers.csv`, `products.csv`, `orders.csv` and `order_items.csv` in a folder named `ecommerce-sales-analysis/` at the project root.

---

## 2. Data Cleaning Process (`src/data_cleaning.py`)

Every dataset is audited, standardized, deduplicated, and validated before loading into DuckDB:

1. **`products.csv` (90 rows -> 90 clean rows)**
   - Trimmed leading/trailing whitespace on `product_name` and `category` (fixed **9** whitespace-padded `category` rows such as `" Kitchen"`, `"Kitchen "`, `" Bedding"`, `"Storage "`, `" Outdoor"`).
   - Normalized `category` casing via `.str.strip().str.title()`, collapsing **24 inconsistent raw category variants** (`"KITCHEN"`, `"kitchen"`, `"decor"`, `"BEDDING"`, etc.) into **8 canonical categories**: `Bath`, `Bedding`, `Decor`, `Furniture`, `Kitchen`, `Lighting`, `Outdoor`, and `Storage`.

2. **`orders.csv` (9,245 rows -> 9,207 clean rows)**
   - Removed **38 exact duplicate order rows** (`order_id` uniqueness enforced).
   - Standardized **7,834 raw missing/empty `discount_code` values** (7,802 after deduplication) to `"NONE"` and added a `has_discount` boolean flag.
   - Standardized `status` and `payment_method` to lowercase trimmed strings and parsed `order_date` (`YYYY-MM-DD HH:MM:SS`).
   - Verified 100% referential integrity against `customers.csv` (0 orphan customer IDs).

3. **`order_items.csv` (15,608 rows -> 15,608 clean rows)**
   - Imputed **199 missing `unit_price` values** (81 in 2024, 118 in 2025) using the observed median `unit_price` for each `(product_id, order_year)` pair (falling back to `list_price` for 2024 and `round(list_price * 1.05, 2)` for 2025, reflecting the catalog-wide +5% price update in 2025).
   - Added a `unit_price_imputed` audit flag plus line-level `gross_revenue` (`quantity * unit_price`) and `net_revenue` (`gross_revenue - discount_amount`).
   - Verified 0 duplicate rows, 0 orphan order/product keys, and non-negative net revenue.

4. **`customers.csv` (3,600 rows -> 3,600 clean rows)**
   - Standardized `state` to uppercase 2-letter codes (35 states), `acquisition_channel` to lowercase snake_case (6 channels), and `signup_date` to ISO `YYYY-MM-DD`.

---

## 3. SQL / DuckDB Warehouse (`sql/`)

`src/duckdb_pipeline.py` executes `sql/01_create_cleaned_tables.sql` and `sql/02_kpi_views.sql` to populate `data/ecommerce.duckdb`:

- **Core Tables:** `dim_customers`, `dim_products`, `fct_orders`, `fct_order_items` (enriched with `unit_cost`, `cogs`, and `gross_profit`)
- **Analytical Mart & KPI Views:**
  - `mart_order_enriched` (order-level financials, customer attributes, and `customer_order_seq` / `is_repeat_order`)
  - `kpi_executive_summary`
  - `kpi_monthly_performance`
  - `kpi_category_performance`
  - `kpi_product_performance`
  - `kpi_channel_performance`
  - `kpi_customer_retention_cohorts`
  - `kpi_state_performance`
  - `kpi_discount_performance`
  - `kpi_payment_method_performance`

---

## 4. Key Business Findings (2024–2025)

### Revenue, Profit & Growth
- **Overall Scale:** Across **9,207 unique orders** (**8,456 completed**, **407 returned**, **344 canceled**), completed orders generated **$1,927,233.40** in gross revenue, **$45,259.12** in discounts, **$1,881,974.28** in net product revenue (plus **$13,135.50** in shipping), and **$925,948.26** in gross profit (**49.20% gross margin**, **$222.56 AOV**).
- **Strong YoY Growth (2024 -> 2025):** Completed orders rose **+18.67%** (3,867 -> 4,589), completed net revenue increased **+21.20%** ($850,786.45 -> $1,031,187.83), and gross profit grew **+27.70%** ($406,661.42 -> $519,286.84), expanding gross margin from **47.80%** to **50.36%** (+256 bps).
- **Seasonality:** **November 2025** (`2025-11`) was the peak revenue month (**$130,083.83** net revenue across 618 completed orders), while **January 2024** (`2024-01`) was the lowest (**$54,389.51**).

### Category & Product Performance
- **Top Revenue Category:** **Furniture** led revenue (**$322,848.81**, 46.17% margin), followed by **Kitchen** (**$279,831.16**, 47.32% margin) and **Decor** (**$277,961.15**, 51.21% margin).
- **Highest Margin Category:** **Storage** achieved the highest gross margin (**55.59%** on $139,684.95 net revenue).
- **Top Products:** **Cotton Patio Chair** ($67,034.90, 44.75% margin), **Classic Dining Chair Pair** ($52,017.94, 42.62% margin), and **Coastal Picture Frame Set** ($44,228.16, 56.00% margin).

### Customer Retention & Marketing Channels
- **Buyer Activation & Repeat Loyalty:** Of **3,600** registered customers, **2,106** placed orders (58.50%). Among ordering customers, **1,379 (65.48%)** are repeat buyers (2+ orders), including **721** customers with 4+ orders.
- **Channel Quality:**
  - **Organic Search** drives the largest revenue (**$773,610.01**, 61.46% buyer conversion, 68.25% repeat rate).
  - **Referral** delivers the highest conversion (**69.48%**), repeat rate (**73.73%**), and buyer lifetime revenue (**$1,105.14 per buyer** / **$746.80 per signup**).
  - **Paid Social** has the lowest conversion (**46.09%**) and repeat rate (**54.83%**), yielding **$286.88 per signup** despite generating the second-highest signup volume (831).

### Returns, Cancellations & Discounts
- **Order Leakage:** **4.42%** of orders were returned (**$116,937.07** net revenue) and **3.74%** were canceled (**$75,921.73** net revenue), representing **$192,858.80** in lost net revenue.
- **Furniture Return Hotspot:** **Furniture** had an **11.72%** order return rate (nearly 3x other categories, which range from 3.99% to 5.06%), led by **Stoneware Bar Stool (19.75%)**, **Linen Loveseat (14.00%)**, **Nordic Storage Bench (13.48%)**, and **Modern Writing Desk (13.40%)**.
- **Discount Margin Trade-off:** Full-price orders (`NONE`) yielded **50.38% gross margin** and **$230.28 AOV**, while `HOLIDAY20` compressed margin to **37.96%** and `SPRING15` to **42.15%** (`WELCOME10`: **45.06%**).

---

## 5. How to Run

Requires Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Then open `http://localhost:8501`.

To rebuild the database and export the Plotly charts to `outputs/`:

```bash
python run_pipeline.py
```

If the raw CSVs are not present, the pipeline uses the files in `data/cleaned/`.

---

## 6. Deploy on Streamlit Community Cloud

1. Push the project to GitHub with `app.py` at the top level of the repository.
2. Sign in at [share.streamlit.io](https://share.streamlit.io) and create a new app.
3. Select your repository and branch, and set the main file path to `app.py`.
4. Under **Advanced settings**, choose **Python 3.12**.
5. Click **Deploy**.
