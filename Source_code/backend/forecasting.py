import sqlite3
from datetime import timedelta
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

DB_PATH = "retail_major.db"
MODEL_PATH = "demand_model.pkl"


def load_daily_product_data():
    """Aggregate daily sales and pricing features per product."""
    conn = sqlite3.connect(DB_PATH)
    query = """
        SELECT
            date,
            product_id,
            SUM(units_sold) AS total_units_sold,
            ROUND(AVG(price), 2) AS avg_price,
            ROUND(AVG(cost_price), 2) AS avg_cost_price,
            ROUND(AVG(discount), 2) AS avg_discount,
            MAX(holiday_promotion) AS has_promotion,
            ROUND(AVG(competitor_pricing), 2) AS avg_competitor_price
        FROM inventory_records
        GROUP BY date, product_id
        ORDER BY date ASC
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    df["date"] = pd.to_datetime(df["date"])
    df["day_of_week"] = df["date"].dt.dayofweek
    df["month"] = df["date"].dt.month
    df["day"] = df["date"].dt.day
    df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)
    df["product_num"] = df["product_id"].str.replace("P", "", regex=False).astype(int)
    return df


def train_and_save_model():
    """Train and compare 3 ML models, then save the best performer."""
    print("Loading data for multi-model ML training...")
    df = load_daily_product_data()

    feature_cols = [
        "product_num",
        "avg_price",
        "avg_discount",
        "has_promotion",
        "avg_competitor_price",
        "day_of_week",
        "month",
        "day",
        "is_weekend",
    ]

    split_index = int(len(df) * 0.8)
    train_df = df.iloc[:split_index]
    test_df = df.iloc[split_index:]

    X_train, y_train = train_df[feature_cols], train_df["total_units_sold"]
    X_test, y_test = test_df[feature_cols], test_df["total_units_sold"]

    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(n_estimators=60, max_depth=12, random_state=42, n_jobs=-1),
        "Gradient Boosting": HistGradientBoostingRegressor(max_iter=100, max_depth=8, random_state=42),
    }

    comparison_results = []
    best_model = None
    best_model_name = None
    best_rmse = float("inf")

    for name, model in candidates.items():
        print(f"Training {name}...")
        model.fit(X_train, y_train)
        preds = model.predict(X_test)

        mae = round(float(mean_absolute_error(y_test, preds)), 2)
        rmse = round(float(np.sqrt(mean_squared_error(y_test, preds))), 2)
        r2 = round(float(r2_score(y_test, preds)), 4)

        comparison_results.append({"model": name, "mae": mae, "rmse": rmse, "r2": r2})

        if rmse < best_rmse:
            best_rmse = rmse
            best_model = model
            best_model_name = name

    for item in comparison_results:
        item["is_best"] = item["model"] == best_model_name

    joblib.dump(
        {
            "model": best_model,
            "best_model_name": best_model_name,
            "features": feature_cols,
            "comparison": comparison_results,
        },
        MODEL_PATH,
    )
    print(f"Best Model: {best_model_name} (RMSE: {best_rmse}). Saved to '{MODEL_PATH}'.")
    return comparison_results


def get_model_comparison():
    """Return saved ML model comparison metrics."""
    artifact = joblib.load(MODEL_PATH)
    return {
        "best_model": artifact["best_model_name"],
        "models": artifact["comparison"],
    }


def forecast_product_demand(product_id: str, days: int = 7):
    """Predict daily demand for the next N days using the best ML model."""
    artifact = joblib.load(MODEL_PATH)
    model = artifact["model"]
    feature_cols = artifact["features"]

    df = load_daily_product_data()
    prod_df = df[df["product_id"] == product_id]
    if prod_df.empty:
        return []

    last_date = prod_df["date"].max()
    recent = prod_df.tail(30)

    avg_price = float(recent["avg_price"].mean())
    avg_discount = float(recent["avg_discount"].mean())
    avg_comp_price = float(recent["avg_competitor_price"].mean())
    product_num = int(product_id.replace("P", ""))

    future_rows = []
    for i in range(1, days + 1):
        future_date = last_date + timedelta(days=i)
        dow = future_date.dayofweek
        row = {
            "product_num": product_num,
            "avg_price": avg_price,
            "avg_discount": avg_discount,
            "has_promotion": 0,
            "avg_competitor_price": avg_comp_price,
            "day_of_week": dow,
            "month": future_date.month,
            "day": future_date.day,
            "is_weekend": 1 if dow in [5, 6] else 0,
        }
        pred = model.predict(pd.DataFrame([row])[feature_cols])[0]
        future_rows.append(
            {
                "date": future_date.strftime("%Y-%m-%d"),
                "predicted_units": max(0, int(round(pred))),
            }
        )

    return future_rows


def simulate_what_if(product_id: str, price: float, discount: float, competitor_price: float, has_promotion: int = 0):
    """Simulate expected daily demand, revenue, and profit under custom pricing."""
    artifact = joblib.load(MODEL_PATH)
    model = artifact["model"]
    feature_cols = artifact["features"]

    df = load_daily_product_data()
    prod_df = df[df["product_id"] == product_id]
    if prod_df.empty:
        return None

    avg_cost = float(prod_df["avg_cost_price"].mean())
    product_num = int(product_id.replace("P", ""))

    # Simulate across a typical 7-day week and average the daily result
    preds = []
    for dow in range(7):
        row = {
            "product_num": product_num,
            "avg_price": price,
            "avg_discount": discount,
            "has_promotion": has_promotion,
            "avg_competitor_price": competitor_price,
            "day_of_week": dow,
            "month": 6,
            "day": 15,
            "is_weekend": 1 if dow in [5, 6] else 0,
        }
        preds.append(max(0.0, float(model.predict(pd.DataFrame([row])[feature_cols])[0])))

    predicted_daily_units = int(round(np.mean(preds)))
    effective_price = round(price * (1 - discount / 100), 2)
    daily_revenue = round(effective_price * predicted_daily_units, 2)
    daily_profit = round((effective_price - avg_cost) * predicted_daily_units, 2)
    margin_pct = round((daily_profit / daily_revenue) * 100, 2) if daily_revenue > 0 else 0.0

    return {
        "product_id": product_id,
        "effective_price": effective_price,
        "avg_cost_price": round(avg_cost, 2),
        "predicted_daily_units": predicted_daily_units,
        "expected_daily_revenue": daily_revenue,
        "expected_daily_profit": daily_profit,
        "expected_margin_pct": margin_pct,
    }


if __name__ == "__main__":
    results = train_and_save_model()
    for r in results:
        print(r)