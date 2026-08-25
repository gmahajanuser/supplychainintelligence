import pandas as pd
from src.database import engine
from utils.logger import get_logger

logger = get_logger(__name__)

def get_supplier_performance() -> pd.DataFrame:
    """Calculates supplier key metrics and comparisons."""
    logger.info("Performing supplier analysis...")
    with engine.connect() as conn:
        df_suppliers = pd.read_sql("SELECT * FROM suppliers", conn)
        df_products = pd.read_sql("SELECT * FROM products", conn)
        
    if df_suppliers.empty:
        return pd.DataFrame()
        
    # Count products supplied per supplier
    prod_counts = df_products.groupby("supplier_id")["product_id"].count().reset_index()
    prod_counts.columns = ["supplier_id", "products_supplied"]
    
    df_perf = pd.merge(df_suppliers, prod_counts, on="supplier_id", how="left").fillna(0)
    
    # Calculate a simple performance score
    # Score = Rating * 40% + (30 / Lead Time) * 30% + (100 / MOQ) * 30%
    # Higher rating, lower lead time, and lower MOQ are better.
    max_rating = 5.0
    min_lead_time = df_perf["lead_time_days"].min() if not df_perf.empty else 1
    min_moq = df_perf["minimum_order_quantity"].min() if not df_perf.empty else 1
    
    def calc_score(row):
        r_part = (row["supplier_rating"] / max_rating) * 40
        lt_part = (min_lead_time / max(1, row["lead_time_days"])) * 30
        moq_part = (min_moq / max(1, row["minimum_order_quantity"])) * 30
        return round(r_part + lt_part + moq_part, 2)
        
    df_perf["performance_score"] = df_perf.apply(calc_score, axis=1)
    
    return df_perf
