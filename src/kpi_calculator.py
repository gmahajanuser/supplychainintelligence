import pandas as pd
from src.database import engine
from src.inventory_optimization import InventoryOptimizationEngine
from utils.logger import get_logger

logger = get_logger(__name__)

def calculate_kpis() -> dict:
    """Calculates top level business KPIs from the database and optimization engine."""
    logger.info("Calculating business KPIs...")
    
    with engine.connect() as conn:
        total_products = pd.read_sql("SELECT COUNT(*) as cnt FROM products WHERE active = 1", conn).iloc[0]["cnt"]
        sales_stats = pd.read_sql("SELECT SUM(quantity) as units, SUM(revenue) as rev FROM sales", conn).iloc[0]
        metrics_df = pd.read_sql("SELECT mae, rmse, mape FROM model_metrics", conn)
        
    opt_engine = InventoryOptimizationEngine()
    df_opt = opt_engine.get_inventory_optimization_data()
    
    # Inventory Value (Stock Quantity * Cost)
    inventory_value = round((df_opt["stock_quantity"] * df_opt["cost"]).sum(), 2) if not df_opt.empty else 0.0
    
    # Risk products counts
    stockout_risk_count = (df_opt["stockout_risk"].isin(["CRITICAL", "HIGH", "MEDIUM"])).sum() if not df_opt.empty else 0
    overstock_count = (df_opt["inventory_status"].isin(["EXCESS", "SEVERE OVERSTOCK"])).sum() if not df_opt.empty else 0
    reorder_count = (df_opt["recommended_order"] > 0).sum() if not df_opt.empty else 0
    
    # Average forecast accuracy (1 - mean(MAPE))
    if not metrics_df.empty:
        avg_mape = metrics_df["mape"].mean()
        forecast_accuracy = round(max(0.0, (1.0 - avg_mape) * 100), 1)
    else:
        forecast_accuracy = 85.0 # default baseline
        
    # Inventory turnover ratio = COGS / Avg Inventory Value
    # Since we don't have historical average inventory value readily, we approximate
    # COGS = Sum(quantity * cost)
    with engine.connect() as conn:
        cogs_val = pd.read_sql("""
            SELECT SUM(s.quantity * p.cost) as cogs 
            FROM sales s 
            JOIN products p ON s.product_id = p.product_id
        """, conn).iloc[0]["cogs"]
    
    cogs_val = cogs_val if cogs_val else 1.0
    inv_turnover = round(cogs_val / max(1.0, inventory_value), 2)
    
    return {
        "total_products": int(total_products),
        "total_revenue": round(float(sales_stats["rev"] or 0.0), 2),
        "total_units_sold": int(sales_stats["units"] or 0),
        "inventory_value": inventory_value,
        "stockout_risk_products": int(stockout_risk_count),
        "overstock_products": int(overstock_count),
        "forecast_accuracy": forecast_accuracy,
        "reorder_required": int(reorder_count),
        "inventory_turnover": inv_turnover
    }
