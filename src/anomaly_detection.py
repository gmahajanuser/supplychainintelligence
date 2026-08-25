import pandas as pd
import numpy as np
from src.database import engine
from utils.logger import get_logger

logger = get_logger(__name__)

def detect_sales_anomalies(threshold_z: float = 3.0) -> pd.DataFrame:
    """Detects sales anomalies using Z-score method on daily sales per product."""
    logger.info(f"Running anomaly detection with Z-threshold {threshold_z}...")
    
    with engine.connect() as conn:
        df_sales = pd.read_sql("""
            SELECT s.sale_id, s.sale_date, s.product_id, p.product_name, s.quantity, s.revenue 
            FROM sales s 
            JOIN products p ON s.product_id = p.product_id
        """, conn)
        
    if df_sales.empty:
        return pd.DataFrame()
        
    # Calculate daily mean and standard deviation of sales quantity per product
    stats = df_sales.groupby("product_id")["quantity"].agg(["mean", "std"]).reset_index()
    stats.columns = ["product_id", "daily_mean", "daily_std"]
    stats["daily_std"] = stats["daily_std"].fillna(0.0)
    
    df_merged = pd.merge(df_sales, stats, on="product_id", how="left")
    
    # Calculate Z-score
    df_merged["z_score"] = df_merged.apply(
        lambda r: (r["quantity"] - r["daily_mean"]) / r["daily_std"] if r["daily_std"] > 0 else 0.0,
        axis=1
    )
    
    # Filter anomalies
    anomalies = df_merged[np.abs(df_merged["z_score"]) > threshold_z].copy()
    anomalies = anomalies.sort_values(by="sale_date", ascending=False)
    
    return anomalies
