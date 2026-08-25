import pandas as pd
import numpy as np
from src.database import engine
from utils.logger import get_logger

logger = get_logger(__name__)

class InventoryOptimizationEngine:
    def __init__(self, service_level: float = 0.95):
        # Service level Z-score mapping
        self.z_scores = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}
        self.z = self.z_scores.get(service_level, 1.65)
        
    def get_inventory_optimization_data(self) -> pd.DataFrame:
        """Calculates safety stock, ROP, stockout risk, overstock, and ABC/XYZ metrics."""
        logger.info("Running inventory optimization engine calculations...")
        
        # Load tables
        with engine.connect() as conn:
            df_products = pd.read_sql("SELECT * FROM products", conn)
            df_sales = pd.read_sql("SELECT * FROM sales", conn)
            df_inventory = pd.read_sql("""
                SELECT product_id, stock_quantity, reserved_quantity, damaged_quantity 
                FROM inventory 
                WHERE inventory_date = (SELECT MAX(inventory_date) FROM inventory)
            """, conn)
            df_forecast = pd.read_sql("SELECT * FROM forecasts", conn)
            
        if df_products.empty or df_sales.empty or df_inventory.empty:
            logger.warning("Missing database tables for inventory optimization.")
            return pd.DataFrame()
            
        # Calculate Average Daily Demand and Std Dev from sales
        # Group by product and date to get daily demand
        df_daily_sales = df_sales.groupby(["product_id", "sale_date"])["quantity"].sum().reset_index()
        sales_stats = df_daily_sales.groupby("product_id")["quantity"].agg(["mean", "std", "sum"]).reset_index()
        sales_stats.columns = ["product_id", "avg_daily_demand", "std_daily_demand", "total_annual_demand"]
        sales_stats["std_daily_demand"] = sales_stats["std_daily_demand"].fillna(0.0)
        
        # Merge product details
        df_opt = pd.merge(df_products, sales_stats, on="product_id", how="left").fillna(0)
        df_opt = pd.merge(df_opt, df_inventory, on="product_id", how="left").fillna(0)
        
        # Merge average forecasted demand (from future forecasts)
        fcst_stats = df_forecast.groupby("product_id")["predicted_demand"].mean().reset_index()
        fcst_stats.columns = ["product_id", "avg_forecasted_daily_demand"]
        df_opt = pd.merge(df_opt, fcst_stats, on="product_id", how="left").fillna(0)
        
        # If no forecast exists, fallback to historical avg_daily_demand
        df_opt["avg_forecasted_daily_demand"] = df_opt.apply(
            lambda r: r["avg_forecasted_daily_demand"] if r["avg_forecasted_daily_demand"] > 0 else r["avg_daily_demand"],
            axis=1
        )
        
        # 1. Lead Time Demand
        df_opt["lead_time_demand"] = df_opt["avg_forecasted_daily_demand"] * df_opt["lead_time_days"]
        
        # 2. Safety Stock = Z * std_dev * sqrt(lead_time)
        df_opt["safety_stock"] = self.z * df_opt["std_daily_demand"] * np.sqrt(df_opt["lead_time_days"])
        df_opt["safety_stock"] = df_opt["safety_stock"].round().astype(int)
        
        # 3. Reorder Point (ROP) = Lead Time Demand + Safety Stock
        df_opt["reorder_point"] = (df_opt["lead_time_demand"] + df_opt["safety_stock"]).round().astype(int)
        
        # 4. Recommended Target Inventory = Lead Time Demand + Safety Stock
        df_opt["recommended_stock"] = df_opt["reorder_point"]
        
        # 5. Reorder Quantity (Recommended Order)
        # If current stock <= reorder point, recommend order to target, respecting MOQ
        def calc_reorder(row):
            if row["stock_quantity"] <= row["reorder_point"]:
                needed = row["recommended_stock"] - row["stock_quantity"]
                return max(int(row["minimum_order_quantity"]), int(needed))
            return 0
            
        df_opt["recommended_order"] = df_opt.apply(calc_reorder, axis=1)
        
        # 6. Stockout Risk Assessment
        # Critical: stockout within 3 days, High: within 7 days, Medium: within 14 days, Low: No risk
        def assess_risk(row):
            current = row["stock_quantity"]
            daily_use = row["avg_forecasted_daily_demand"]
            if daily_use <= 0:
                return "LOW"
            days_to_depletion = current / daily_use
            if days_to_depletion <= 3:
                return "CRITICAL"
            elif days_to_depletion <= 7:
                return "HIGH"
            elif days_to_depletion <= 14:
                return "MEDIUM"
            return "LOW"
            
        df_opt["stockout_risk"] = df_opt.apply(assess_risk, axis=1)
        
        # Days until stockout helper
        df_opt["days_until_stockout"] = df_opt.apply(
            lambda r: round(r["stock_quantity"] / r["avg_forecasted_daily_demand"], 1) if r["avg_forecasted_daily_demand"] > 0 else 999.0,
            axis=1
        )
        
        # 7. Overstock Detection
        # Normal, Excess, Severe Overstock
        def detect_overstock(row):
            excess = row["stock_quantity"] - row["recommended_stock"]
            if excess <= 0:
                return "NORMAL"
            ratio = row["stock_quantity"] / max(1, row["recommended_stock"])
            if ratio > 2.0:
                return "SEVERE OVERSTOCK"
            return "EXCESS"
            
        df_opt["inventory_status"] = df_opt.apply(
            lambda r: "REORDER REQUIRED" if r["recommended_order"] > 0 else (detect_overstock(r)),
            axis=1
        )
        
        # Excess units & value
        df_opt["excess_units"] = df_opt.apply(
            lambda r: max(0, int(r["stock_quantity"] - r["recommended_stock"])),
            axis=1
        )
        df_opt["excess_inventory_value"] = (df_opt["excess_units"] * df_opt["cost"]).round(2)
        
        # 8. ABC Analysis (Annual consumption value = Total Demand * Cost)
        df_opt["annual_consumption_value"] = df_opt["total_annual_demand"] * df_opt["cost"]
        df_opt = df_opt.sort_values(by="annual_consumption_value", ascending=False)
        
        # Running sum percentage
        total_val = df_opt["annual_consumption_value"].sum()
        if total_val > 0:
            df_opt["cum_percentage"] = df_opt["annual_consumption_value"].cumsum() / total_val
        else:
            df_opt["cum_percentage"] = 0.0
            
        def abc_class(pct):
            if pct <= 0.80:
                return "A"
            elif pct <= 0.95:
                return "B"
            return "C"
            
        df_opt["abc_class"] = df_opt["cum_percentage"].apply(abc_class)
        
        # 9. XYZ Analysis (Coefficient of Variation CV = std / mean)
        df_opt["cv_demand"] = df_opt.apply(
            lambda r: r["std_daily_demand"] / r["avg_daily_demand"] if r["avg_daily_demand"] > 0 else 999.0,
            axis=1
        )
        
        def xyz_class(cv):
            if cv <= 0.5:
                return "X"
            elif cv <= 1.2:
                return "Y"
            return "Z"
            
        df_opt["xyz_class"] = df_opt["cv_demand"].apply(xyz_class)
        
        # Combined class
        df_opt["combined_class"] = df_opt["abc_class"] + df_opt["xyz_class"]
        
        return df_opt
