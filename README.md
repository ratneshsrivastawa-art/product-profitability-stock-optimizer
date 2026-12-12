# RetailIQ Analytics — Product Profitability & Stock Optimization System

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-ML%20Forecasting-F7931E?logo=scikitlearn&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-Interactive%20UI-FF6384?logo=chartdotjs&logoColor=white)

An end-to-end retail intelligence and decision-support web platform that transforms raw multi-store inventory logs into actionable profitability insights, machine learning demand forecasts, dynamic pricing simulations, statistical reorder alerts, and ROI-ranked working capital allocations.

---

## Key Features

### 1. Executive Overview & Automated AI Insights
- **Live Business KPIs:** Tracks Total Revenue (`₹49.50 Cr`), Total Net Profit (`₹14.49 Cr`), Overall Profit Margin (`29.27%`), and Total Units Sold (`99,75,582`) across `73,100` daily records.
- **Automated Insight Engine:** Dynamically identifies top-performing categories, highest-earning stores, urgent reorder counts, and overpriced SKUs relative to competitors.
- **Interactive Visualizations:** Compares Category Revenue vs. Profit and analyzes external demand drivers across **Seasonality**, **Weather Conditions**, and **Holiday Promotions**.
- **Global Filtering:** Slice every KPI, chart, and table by **Store ID (`S001–S005`)** and **Region (`East`, `North`, `South`, `West`)** in real time.

### 2. Multi-Model ML Demand Forecasting
- **Automated Model Benchmarking:** Trains and evaluates **Linear Regression**, **Random Forest Regressor**, and **Histogram-based Gradient Boosting (`HistGradientBoostingRegressor`)** on an 80/20 chronological split and selects the lowest-RMSE model automatically.
- **Flexible Forecast Horizons:** Generates **7-day, 14-day, or 30-day** daily unit demand forecasts per SKU (`P0001–P0020`).

### 3. "What-If" Pricing Simulator & Competitor Gap Analysis
- **Scenario Simulation:** Adjust selling price (`₹`), discount percentage (`0%–50%`), competitor price, and holiday/promotion status to simulate expected daily unit demand, effective price, revenue, and net profit margin.
- **Competitor Price Gap Chart:** Visualizes price differences (`Our Price - Competitor Price`) across all products to highlight margin upside and discount opportunities.

### 4. Statistical Stock Optimization & ABC Classification
- **Stochastic Inventory Control:** Computes **Safety Stock**, **Reorder Point (ROP)**, and **Overstock Thresholds** at a 95% service level (`Z = 1.65`) with customizable supplier lead times.
- **Profit-Share ABC Tiering:** Segments SKUs into **Class A** (top 70% cumulative profit), **Class B** (70%–90%), and **Class C** (bottom 10%).
- **Product Deep-Dive Modal:** Clicking any Product ID opens a detailed modal with monthly unit sales trends and store-by-store inventory levels.
- **One-Click Exports:** Download filtered urgent reorder lists as `reorder_report.csv` or generate a print-ready executive PDF report.

### 5. Smart Capital & Stock Investment Advisor
- **Budget Optimization:** Allocates a user-defined working capital budget (default `₹5,00,000`) using a greedy priority score combining **Unit ROI (%)**, **Daily Profit Velocity**, and a **1.25× urgency multiplier** for `Reorder Now` items.
- **Live CSV Dataset Upload:** Upload a custom retail CSV from the dashboard to automatically rebuild the SQLite database and retrain all ML models.

---

## System Architecture

```text
retail_store_inventory.csv (73,100 rows)
        │
        ▼
[ load_data.py ] ──► ETL Cleaning & Financial Feature Engineering
        │
        ▼
[ retail_major.db ] ──► Indexed SQLite 3 Database (4 B-Tree Indexes)
        │
        ├──► [ forecasting.py ] ──► Multi-Model Training ──► [ demand_model.pkl ]
        │
        └──► [ analytics.py ]   ──► KPIs, ABC, Safety Stock, ROP & Capital Advisor
                    │
                    ▼
             [ main.py ] ───────► FastAPI REST Server (16 Endpoints)
                    │
                    ▼
     [ index.html + script.js + style.css ] ──► 5-Tab Dashboard (Light/Dark Mode)
