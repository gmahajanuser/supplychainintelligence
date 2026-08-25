import pandas as pd
import numpy as np
from utils.logger import get_logger

logger = get_logger(__name__)

def clean_suppliers(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Cleaning suppliers data...")
    df = df.drop_duplicates(subset=["supplier_id"]).copy()
    df["supplier_name"] = df["supplier_name"].fillna("Unknown Supplier")
    df["contact_email"] = df["contact_email"].fillna("contact@unknown.com")
    df["lead_time_days"] = df["lead_time_days"].fillna(7).astype(int)
    df["minimum_order_quantity"] = df["minimum_order_quantity"].fillna(1).astype(int)
    df["unit_cost"] = df["unit_cost"].fillna(0.0).astype(float)
    df["supplier_rating"] = df["supplier_rating"].fillna(5.0).astype(float)
    return df

def clean_products(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Cleaning products data...")
    df = df.drop_duplicates(subset=["product_id"]).copy()
    df["product_name"] = df["product_name"].fillna("Unnamed Product")
    df["category"] = df["category"].fillna("General")
    df["subcategory"] = df["subcategory"].fillna("General")
    df["price"] = df["price"].fillna(0.0).astype(float)
    df["cost"] = df["cost"].fillna(0.0).astype(float)
    df["lead_time_days"] = df["lead_time_days"].fillna(7).astype(int)
    df["minimum_order_quantity"] = df["minimum_order_quantity"].fillna(1).astype(int)
    df["active"] = df["active"].fillna(True).astype(bool)
    return df

def clean_sales(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Cleaning sales data...")
    df = df.drop_duplicates(subset=["sale_id"]).copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    df["quantity"] = df["quantity"].fillna(0).astype(int)
    df["unit_price"] = df["unit_price"].fillna(0.0).astype(float)
    df["discount"] = df["discount"].fillna(0.0).astype(float)
    
    # Recalculate revenue dynamically to ensure correctness
    df["revenue"] = round(df["quantity"] * df["unit_price"] * (1.0 - df["discount"]), 2)
    df["promotion_flag"] = df["promotion_flag"].fillna(False).astype(bool)
    return df

def clean_inventory(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Cleaning inventory data...")
    df = df.drop_duplicates(subset=["inventory_id"]).copy()
    df["inventory_date"] = pd.to_datetime(df["inventory_date"]).dt.date
    df["stock_quantity"] = df["stock_quantity"].fillna(0).astype(int)
    df["reserved_quantity"] = df["reserved_quantity"].fillna(0).astype(int)
    df["damaged_quantity"] = df["damaged_quantity"].fillna(0).astype(int)
    return df
