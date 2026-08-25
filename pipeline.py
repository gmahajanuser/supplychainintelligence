import os
import pandas as pd
from config import DATA_RAW_DIR, DB_URL, DB_TYPE
from src.database import init_db, engine
from src.data_loader import generate_synthetic_data
from src.data_cleaning import clean_suppliers, clean_products, clean_sales, clean_inventory
from src.validation import validate_dataframe
from utils.logger import get_logger

logger = get_logger(__name__)

# Schemas for validation
SCHEMAS = {
    "suppliers": {
        "required_cols": ["supplier_id", "supplier_name", "lead_time_days", "unit_cost"],
        "non_nullable_cols": ["supplier_id", "supplier_name"],
        "non_negative_cols": ["lead_time_days", "minimum_order_quantity", "unit_cost"]
    },
    "products": {
        "required_cols": ["product_id", "product_name", "category", "price", "cost", "lead_time_days"],
        "non_nullable_cols": ["product_id", "product_name", "category"],
        "non_negative_cols": ["price", "cost", "lead_time_days", "minimum_order_quantity"]
    },
    "sales": {
        "required_cols": ["sale_id", "sale_date", "product_id", "quantity", "unit_price"],
        "non_nullable_cols": ["sale_id", "sale_date", "product_id"],
        "non_negative_cols": ["quantity", "unit_price", "discount", "revenue"]
    },
    "inventory": {
        "required_cols": ["inventory_id", "inventory_date", "product_id", "stock_quantity"],
        "non_nullable_cols": ["inventory_id", "inventory_date", "product_id"],
        "non_negative_cols": ["stock_quantity", "reserved_quantity", "damaged_quantity"]
    }
}

def run_pipeline():
    logger.info("Starting ETL Pipeline...")
    
    # 1. Init Database
    if not init_db():
        logger.error("Failed to initialize database. Aborting pipeline.")
        return False
        
    # 2. Check and generate synthetic data if raw data is missing
    raw_files = ["suppliers.csv", "products.csv", "sales.csv", "inventory.csv"]
    missing_files = [f for f in raw_files if not os.path.exists(os.path.join(DATA_RAW_DIR, f))]
    
    if missing_files:
        logger.info(f"Missing raw files {missing_files}. Triggering synthetic data generation.")
        generate_synthetic_data()
        
    try:
        # Load Raw Data
        df_suppliers = pd.read_csv(os.path.join(DATA_RAW_DIR, "suppliers.csv"))
        df_products = pd.read_csv(os.path.join(DATA_RAW_DIR, "products.csv"))
        df_sales = pd.read_csv(os.path.join(DATA_RAW_DIR, "sales.csv"))
        df_inventory = pd.read_csv(os.path.join(DATA_RAW_DIR, "inventory.csv"))
        
        # Clean Data
        df_suppliers = clean_suppliers(df_suppliers)
        df_products = clean_products(df_products)
        df_sales = clean_sales(df_sales)
        df_inventory = clean_inventory(df_inventory)
        
        # Validate Data
        if not (validate_dataframe(df_suppliers, SCHEMAS["suppliers"], "suppliers") and
                validate_dataframe(df_products, SCHEMAS["products"], "products") and
                validate_dataframe(df_sales, SCHEMAS["sales"], "sales") and
                validate_dataframe(df_inventory, SCHEMAS["inventory"], "inventory")):
            logger.error("Data validation failed. Aborting pipeline.")
            return False
            
        # Load into SQL database
        # We overwrite tables to make the process idempotent and repeatable
        logger.info("Loading cleaned data into the database...")
        
        # Use connection to execute writes
        with engine.begin() as conn:
            df_suppliers.to_sql("suppliers", con=conn, if_exists="replace", index=False)
            df_products.to_sql("products", con=conn, if_exists="replace", index=False)
            df_sales.to_sql("sales", con=conn, if_exists="replace", index=False)
            df_inventory.to_sql("inventory", con=conn, if_exists="replace", index=False)
            
        logger.info("ETL Pipeline completed successfully! Cleaned datasets saved to database.")
        return True
        
    except Exception as e:
        logger.error(f"ETL Pipeline failed due to an error: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    run_pipeline()
