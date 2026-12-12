import math
import sqlite3
import pandas as pd

DB_PATH = "retail_major.db"

COST_RATIOS = {
    "Groceries": 0.78,
    "Electronics": 0.70,
    "Furniture": 0.65,
    "Clothing": 0.55,
    "Toys": 0.50,
}


def get_connection():
    return sqlite3.connect(DB_PATH)


def build_where_clause(store_id=None, region=None):
    """Build parameterized SQL WHERE clause for store and region filters."""
    conditions = []
    params = []
    if store_id and store_id != "ALL":
        conditions.append("store_id = ?")
        params.append(store_id)
    if region and region != "ALL":
        conditions.append("region = ?")
        params.append(region)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return where_sql, params


def get_filters():
    """Return available stores and regions for dashboard dropdowns."""
    conn = get_connection()
    stores = [r[0] for r in conn.execute("SELECT DISTINCT store_id FROM inventory_records ORDER BY store_id").fetchall()]
    regions = [r[0] for r in conn.execute("SELECT DISTINCT region FROM inventory_records ORDER BY region").fetchall()]
    conn.close()
    return {"stores": stores, "regions": regions}


def get_kpi_summary(store_id=None, region=None):
    """Return high-level business KPIs with optional store/region filtering."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)
    query = f"""
        SELECT
            ROUND(SUM(revenue), 2) AS total_revenue,
            ROUND(SUM(profit), 2) AS total_profit,
            SUM(units_sold) AS total_units_sold,
            COUNT(DISTINCT product_id) AS total_products,
            COUNT(DISTINCT store_id) AS total_stores
        FROM inventory_records
        {where_sql}
    """
    row = conn.execute(query, params).fetchone()
    conn.close()

    total_revenue = row[0] or 0.0
    total_profit = row[1] or 0.0
    overall_margin = round((total_profit / total_revenue) * 100, 2) if total_revenue > 0 else 0.0

    return {
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "overall_margin_pct": overall_margin,
        "total_units_sold": int(row[2] or 0),
        "total_products": int(row[3] or 0),
        "total_stores": int(row[4] or 0),
    }


def get_product_profitability_and_abc(store_id=None, region=None):
    """Calculate profitability metrics and ABC classification per product."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)
    query = f"""
        SELECT
            product_id,
            category,
            ROUND(SUM(revenue), 2) AS total_revenue,
            ROUND(SUM(profit), 2) AS total_profit,
            SUM(units_sold) AS total_units_sold,
            ROUND(AVG(price), 2) AS avg_price,
            ROUND(AVG(cost_price), 2) AS avg_cost_price,
            ROUND(AVG(competitor_pricing), 2) AS avg_competitor_price
        FROM inventory_records
        {where_sql}
        GROUP BY product_id, category
    """
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    if df.empty:
        return []

    df["profit_margin_pct"] = ((df["total_profit"] / df["total_revenue"]) * 100).round(2)
    df = df.sort_values(by="total_profit", ascending=False).reset_index(drop=True)

    total_profit_sum = df["total_profit"].sum()
    df["profit_share_pct"] = ((df["total_profit"] / total_profit_sum) * 100).round(2) if total_profit_sum > 0 else 0.0
    df["cumulative_share_pct"] = df["profit_share_pct"].cumsum().round(2)

    def assign_abc(cum_pct):
        if cum_pct <= 70:
            return "A"
        elif cum_pct <= 90:
            return "B"
        return "C"

    df["abc_class"] = df["cumulative_share_pct"].apply(assign_abc)
    return df.to_dict(orient="records")


def get_stock_optimization(lead_time_days=7, service_level_z=1.65, store_id=None, region=None):
    """Calculate Safety Stock, Reorder Point (ROP), and Stock Status."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)

    demand_df = pd.read_sql_query(
        f"""
        SELECT product_id, date, SUM(units_sold) AS daily_sales
        FROM inventory_records
        {where_sql}
        GROUP BY product_id, date
        """,
        conn,
        params=params,
    )

    extra_cond = f"{where_sql} AND" if where_sql else "WHERE"
    latest_stock_df = pd.read_sql_query(
        f"""
        SELECT product_id, SUM(inventory_level) AS current_stock
        FROM inventory_records
        {extra_cond} date = (SELECT MAX(date) FROM inventory_records)
        GROUP BY product_id
        """,
        conn,
        params=params,
    )
    conn.close()

    if demand_df.empty or latest_stock_df.empty:
        return []

    stats = (
        demand_df.groupby("product_id")["daily_sales"]
        .agg(["mean", "std"])
        .reset_index()
        .rename(columns={"mean": "avg_daily_demand", "std": "std_daily_demand"})
    )

    merged = pd.merge(stats, latest_stock_df, on="product_id", how="inner")

    results = []
    for _, row in merged.iterrows():
        avg_d = float(row["avg_daily_demand"])
        std_d = float(row["std_daily_demand"]) if pd.notna(row["std_daily_demand"]) else 0.0
        current_stock = int(row["current_stock"])

        safety_stock = math.ceil(service_level_z * std_d * math.sqrt(lead_time_days))
        reorder_point = math.ceil((avg_d * lead_time_days) + safety_stock)
        overstock_threshold = math.ceil(reorder_point * 1.8)

        if current_stock <= reorder_point:
            status = "Reorder Now"
            recommended_order = max(0, (reorder_point + safety_stock) - current_stock)
        elif current_stock >= overstock_threshold:
            status = "Overstocked"
            recommended_order = 0
        else:
            status = "Optimal"
            recommended_order = 0

        results.append(
            {
                "product_id": row["product_id"],
                "current_stock": current_stock,
                "avg_daily_demand": round(avg_d, 2),
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "stock_status": status,
                "recommended_order_qty": int(recommended_order),
            }
        )

    return sorted(results, key=lambda x: x["recommended_order_qty"], reverse=True)


def get_category_performance(store_id=None, region=None):
    """Return revenue and profit grouped by category."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)
    query = f"""
        SELECT
            category,
            ROUND(SUM(revenue), 2) AS total_revenue,
            ROUND(SUM(profit), 2) AS total_profit,
            SUM(units_sold) AS total_units_sold
        FROM inventory_records
        {where_sql}
        GROUP BY category
        ORDER BY total_profit DESC
    """
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df.to_dict(orient="records")


def get_external_impact(store_id=None, region=None):
    """Analyze sales and profit impact across Seasonality, Weather, and Promotions."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)

    season_df = pd.read_sql_query(
        f"""
        SELECT seasonality AS label, ROUND(AVG(units_sold), 2) AS avg_units, ROUND(SUM(profit), 2) AS total_profit
        FROM inventory_records {where_sql}
        GROUP BY seasonality ORDER BY total_profit DESC
        """,
        conn,
        params=params,
    )

    weather_df = pd.read_sql_query(
        f"""
        SELECT weather_condition AS label, ROUND(AVG(units_sold), 2) AS avg_units, ROUND(SUM(profit), 2) AS total_profit
        FROM inventory_records {where_sql}
        GROUP BY weather_condition ORDER BY avg_units DESC
        """,
        conn,
        params=params,
    )

    promo_df = pd.read_sql_query(
        f"""
        SELECT
            CASE WHEN holiday_promotion = 1 THEN 'Holiday / Promo' ELSE 'Regular Day' END AS label,
            ROUND(AVG(units_sold), 2) AS avg_units,
            ROUND(SUM(profit), 2) AS total_profit
        FROM inventory_records {where_sql}
        GROUP BY holiday_promotion
        """,
        conn,
        params=params,
    )
    conn.close()

    return {
        "seasonality": season_df.to_dict(orient="records"),
        "weather": weather_df.to_dict(orient="records"),
        "promotion": promo_df.to_dict(orient="records"),
    }


def process_and_load_csv(csv_path: str):
    """Clean an uploaded CSV, engineer profit features, and replace SQLite table."""
    df = pd.read_csv(csv_path)
    df.columns = [
        "date", "store_id", "product_id", "category", "region",
        "inventory_level", "units_sold", "units_ordered", "demand_forecast",
        "price", "discount", "weather_condition", "holiday_promotion",
        "competitor_pricing", "seasonality",
    ]
    df["demand_forecast"] = df["demand_forecast"].clip(lower=0)
    df["cost_price"] = (df["price"] * df["category"].map(COST_RATIOS).fillna(0.65)).round(2)
    df["effective_price"] = (df["price"] * (1 - df["discount"] / 100)).round(2)
    df["revenue"] = (df["effective_price"] * df["units_sold"]).round(2)
    df["total_cost"] = (df["cost_price"] * df["units_sold"]).round(2)
    df["profit"] = (df["revenue"] - df["total_cost"]).round(2)
    df["profit_margin_pct"] = df.apply(
        lambda r: round((r["profit"] / r["revenue"]) * 100, 2) if r["revenue"] > 0 else 0.0,
        axis=1,
    )

    conn = get_connection()
    df.to_sql("inventory_records", conn, if_exists="replace", index=False)
    cursor = conn.cursor()
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_date ON inventory_records(date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_product ON inventory_records(product_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_store ON inventory_records(store_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_category ON inventory_records(category)")
    conn.commit()
    row_count = len(df)
    conn.close()
    return row_count
def get_smart_insights(store_id=None, region=None):
    """Generate automated, actionable business insights from filtered data."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)

    top_cat = conn.execute(
        f"""
        SELECT category, ROUND(SUM(profit), 2) AS total_profit,
               ROUND((SUM(profit) / NULLIF(SUM(revenue), 0)) * 100, 2) AS margin
        FROM inventory_records {where_sql}
        GROUP BY category ORDER BY total_profit DESC LIMIT 1
        """,
        params,
    ).fetchone()

    top_store = conn.execute(
        f"""
        SELECT store_id, ROUND(SUM(profit), 2) AS total_profit
        FROM inventory_records {where_sql}
        GROUP BY store_id ORDER BY total_profit DESC LIMIT 1
        """,
        params,
    ).fetchone()

    price_gap = conn.execute(
        f"""
        SELECT COUNT(DISTINCT product_id)
        FROM (
            SELECT product_id, AVG(price) AS avg_p, AVG(competitor_pricing) AS avg_c
            FROM inventory_records {where_sql}
            GROUP BY product_id
            HAVING avg_p > avg_c
        )
        """,
        params,
    ).fetchone()
    conn.close()

    stock_alerts = get_stock_optimization(lead_time_days=7, store_id=store_id, region=region)
    reorder_count = sum(1 for item in stock_alerts if item["stock_status"] == "Reorder Now")

    insights = []
    if top_cat:
        insights.append(
            f"Top Profit Driver: '{top_cat[0]}' leads with ₹{top_cat[1]:,.2f} profit ({top_cat[2]}% margin)."
        )
    if top_store:
        insights.append(
            f"Best Performing Store: Store '{top_store[0]}' generated the highest profit of ₹{top_store[1]:,.2f}."
        )
    insights.append(
        f"Inventory Alert: {reorder_count} out of {len(stock_alerts)} products are currently below their Reorder Point."
    )
    if price_gap and price_gap[0] > 0:
        insights.append(
            f"Pricing Opportunity: {price_gap[0]} products are priced higher than competitors—review discounts to boost volume."
        )

    return insights


def get_competitor_price_gap(store_id=None, region=None):
    """Compare average selling price vs. competitor price per product."""
    conn = get_connection()
    where_sql, params = build_where_clause(store_id, region)
    query = f"""
        SELECT
            product_id,
            category,
            ROUND(AVG(price), 2) AS our_price,
            ROUND(AVG(competitor_pricing), 2) AS competitor_price,
            ROUND(AVG(price) - AVG(competitor_pricing), 2) AS price_gap
        FROM inventory_records
        {where_sql}
        GROUP BY product_id, category
        ORDER BY price_gap DESC
    """
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    if df.empty:
        return []

    def get_suggestion(gap):
        if gap > 1.0:
            return "Priced High (Consider Discount)"
        elif gap < -1.0:
            return "Priced Low (Margin Upside)"
        return "Competitive"

    df["recommendation"] = df["price_gap"].apply(get_suggestion)
    return df.to_dict(orient="records")


def get_product_deep_dive(product_id: str):
    """Return monthly sales trend, store-wise stock, and pricing summary for a single product."""
    conn = get_connection()

    summary = conn.execute(
        """
        SELECT
            product_id,
            category,
            ROUND(SUM(revenue), 2),
            ROUND(SUM(profit), 2),
            ROUND(AVG(price), 2),
            ROUND(AVG(competitor_pricing), 2),
            ROUND(AVG(cost_price), 2)
        FROM inventory_records
        WHERE product_id = ?
        GROUP BY product_id, category
        """,
        (product_id,),
    ).fetchone()

    if not summary:
        conn.close()
        return None

    monthly_df = pd.read_sql_query(
        """
        SELECT SUBSTR(date, 1, 7) AS month, SUM(units_sold) AS units_sold, ROUND(SUM(profit), 2) AS profit
        FROM inventory_records
        WHERE product_id = ?
        GROUP BY month
        ORDER BY month ASC
        """,
        conn,
        params=(product_id,),
    )

    store_stock_df = pd.read_sql_query(
        """
        SELECT store_id, region, inventory_level
        FROM inventory_records
        WHERE product_id = ? AND date = (SELECT MAX(date) FROM inventory_records)
        ORDER BY store_id ASC
        """,
        conn,
        params=(product_id,),
    )
    conn.close()

    return {
        "product_id": summary[0],
        "category": summary[1],
        "total_revenue": summary[2],
        "total_profit": summary[3],
        "avg_price": summary[4],
        "avg_competitor_price": summary[5],
        "avg_cost_price": summary[6],
        "monthly_trend": monthly_df.to_dict(orient="records"),
        "store_stock": store_stock_df.to_dict(orient="records"),
    }
def get_investment_recommendations(budget: float = 500000.0, store_id=None, region=None):
    abc_data = get_product_profitability_and_abc(store_id=store_id, region=region)
    stock_data = get_stock_optimization(lead_time_days=7, store_id=store_id, region=region)

    if not abc_data or not stock_data:
        return {"summary": {}, "allocations": []}

    stock_map = {item["product_id"]: item for item in stock_data}
    candidates = []

    for prod in abc_data:
        pid = prod["product_id"]
        st = stock_map.get(pid)
        if not st:
            continue

        unit_cost = float(prod["avg_cost_price"])
        total_units = int(prod["total_units_sold"])
        total_profit = float(prod["total_profit"])
        unit_profit = (total_profit / total_units) if total_units > 0 else 0.0
        roi_pct = round((unit_profit / unit_cost) * 100, 2) if unit_cost > 0 else 0.0
        avg_daily_demand = float(st["avg_daily_demand"])
        daily_profit_velocity = round(unit_profit * avg_daily_demand, 2)

        if st["stock_status"] == "Overstocked" or unit_profit <= 0:
            continue

        target_units = st["recommended_order_qty"] if st["recommended_order_qty"] > 0 else math.ceil(avg_daily_demand * 7)
        urgency_bonus = 1.25 if st["stock_status"] == "Reorder Now" else 1.0
        priority_score = round((roi_pct * 0.5 + (daily_profit_velocity / 100.0) * 0.5) * urgency_bonus, 2)

        candidates.append({
            "product_id": pid,
            "category": prod["category"],
            "abc_class": prod["abc_class"],
            "stock_status": st["stock_status"],
            "unit_cost": round(unit_cost, 2),
            "unit_profit": round(unit_profit, 2),
            "roi_pct": roi_pct,
            "target_units": int(target_units),
            "priority_score": priority_score,
        })

    candidates.sort(key=lambda x: x["priority_score"], reverse=True)

    remaining_budget = float(budget)
    total_invested = 0.0
    total_expected_profit = 0.0
    allocations = []

    for item in candidates:
        if remaining_budget < item["unit_cost"]:
            continue

        max_affordable = int(remaining_budget // item["unit_cost"])
        units_to_buy = min(item["target_units"], max_affordable)

        if units_to_buy <= 0:
            continue

        capital_required = round(units_to_buy * item["unit_cost"], 2)
        expected_profit = round(units_to_buy * item["unit_profit"], 2)

        remaining_budget = round(remaining_budget - capital_required, 2)
        total_invested = round(total_invested + capital_required, 2)
        total_expected_profit = round(total_expected_profit + expected_profit, 2)

        verdict = "Top ROI + Urgent Restock" if item["stock_status"] == "Reorder Now" else "High Margin Growth"

        allocations.append({
            "product_id": item["product_id"],
            "category": item["category"],
            "abc_class": item["abc_class"],
            "unit_cost": item["unit_cost"],
            "roi_pct": item["roi_pct"],
            "units_to_buy": units_to_buy,
            "capital_required": capital_required,
            "expected_profit": expected_profit,
            "verdict": verdict,
        })

    expected_roi = round((total_expected_profit / total_invested) * 100, 2) if total_invested > 0 else 0.0

    return {
        "summary": {
            "budget_entered": round(float(budget), 2),
            "total_invested": total_invested,
            "remaining_budget": remaining_budget,
            "expected_profit": total_expected_profit,
            "expected_roi_pct": expected_roi,
        },
        "allocations": allocations,
    }