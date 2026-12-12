import csv
import io
import os
import shutil
from typing import Optional
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from analytics import (
    get_category_performance,
    get_competitor_price_gap,
    get_external_impact,
    get_filters,
    get_investment_recommendations,
    get_kpi_summary,
    get_product_deep_dive,
    get_product_profitability_and_abc,
    get_smart_insights,
    get_stock_optimization,
    process_and_load_csv,
)
from forecasting import (
    forecast_product_demand,
    get_model_comparison,
    simulate_what_if,
    train_and_save_model,
)

app = FastAPI(
    title="Product Profitability & Stock Optimization API",
    version="3.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class WhatIfRequest(BaseModel):
    product_id: str
    price: float
    discount: float
    competitor_price: float
    has_promotion: int = 0


@app.get("/")
def health_check():
    return {
        "status": "online",
        "message": "Product Profitability & Stock Optimization API v3.1 is running.",
    }


@app.get("/api/filters")
def fetch_filters():
    return get_filters()


@app.get("/api/insights")
def fetch_smart_insights(store_id: Optional[str] = None, region: Optional[str] = None):
    return {"insights": get_smart_insights(store_id=store_id, region=region)}


@app.get("/api/kpis")
def fetch_kpis(store_id: Optional[str] = None, region: Optional[str] = None):
    return get_kpi_summary(store_id=store_id, region=region)


@app.get("/api/profitability")
def fetch_profitability(store_id: Optional[str] = None, region: Optional[str] = None):
    return get_product_profitability_and_abc(store_id=store_id, region=region)


@app.get("/api/stock-optimization")
def fetch_stock_optimization(
    lead_time_days: int = Query(default=7, ge=1, le=60),
    service_level_z: float = Query(default=1.65, ge=1.0, le=3.0),
    store_id: Optional[str] = None,
    region: Optional[str] = None,
):
    return get_stock_optimization(
        lead_time_days=lead_time_days,
        service_level_z=service_level_z,
        store_id=store_id,
        region=region,
    )


@app.get("/api/categories")
def fetch_categories(store_id: Optional[str] = None, region: Optional[str] = None):
    return get_category_performance(store_id=store_id, region=region)


@app.get("/api/external-impact")
def fetch_external_impact(store_id: Optional[str] = None, region: Optional[str] = None):
    return get_external_impact(store_id=store_id, region=region)


@app.get("/api/competitor-gap")
def fetch_competitor_gap(store_id: Optional[str] = None, region: Optional[str] = None):
    return get_competitor_price_gap(store_id=store_id, region=region)


@app.get("/api/product/{product_id}")
def fetch_product_deep_dive(product_id: str):
    data = get_product_deep_dive(product_id.upper())
    if not data:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found.")
    return data


@app.get("/api/model-comparison")
def fetch_model_comparison():
    return get_model_comparison()


@app.get("/api/forecast/{product_id}")
def fetch_demand_forecast(product_id: str, days: int = Query(default=7, ge=1, le=30)):
    forecast = forecast_product_demand(product_id.upper(), days=days)
    if not forecast:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found.")
    return {
        "product_id": product_id.upper(),
        "forecast_days": days,
        "predictions": forecast,
    }


@app.post("/api/simulate")
def run_what_if_simulation(req: WhatIfRequest):
    result = simulate_what_if(
        product_id=req.product_id.upper(),
        price=req.price,
        discount=req.discount,
        competitor_price=req.competitor_price,
        has_promotion=req.has_promotion,
    )
    if not result:
        raise HTTPException(status_code=404, detail=f"Product '{req.product_id}' not found.")
    return result


@app.get("/api/investment-advisor")
def fetch_investment_advisor(
    budget: float = Query(default=500000.0, gt=0),
    store_id: Optional[str] = None,
    region: Optional[str] = None,
):
    return get_investment_recommendations(
        budget=budget,
        store_id=store_id,
        region=region,
    )


@app.get("/api/export-reorder")
def export_reorder_csv(
    lead_time_days: int = Query(default=7, ge=1, le=60),
    store_id: Optional[str] = None,
    region: Optional[str] = None,
):
    stock_data = get_stock_optimization(
        lead_time_days=lead_time_days,
        store_id=store_id,
        region=region,
    )
    reorder_items = [item for item in stock_data if item["stock_status"] == "Reorder Now"]

    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "product_id",
            "current_stock",
            "avg_daily_demand",
            "safety_stock",
            "reorder_point",
            "stock_status",
            "recommended_order_qty",
        ],
    )
    writer.writeheader()
    writer.writerows(reorder_items)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=reorder_report.csv"},
    )


@app.post("/api/upload-csv")
async def upload_new_dataset(file: UploadFile = File(...)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    temp_path = "uploaded_dataset.csv"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        rows = process_and_load_csv(temp_path)
        train_and_save_model()
        return {
            "message": f"Dataset uploaded successfully. {rows} rows processed and ML models retrained."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process CSV: {str(e)}")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)