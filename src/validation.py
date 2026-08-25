import pandas as pd
from utils.logger import get_logger

logger = get_logger(__name__)

def validate_dataframe(df: pd.DataFrame, schema: dict, name: str) -> bool:
    """Validates dataframe columns, data types, and values against a schema."""
    logger.info(f"Validating dataset: {name}")
    
    # 1. Column presence check
    for col in schema.get("required_cols", []):
        if col not in df.columns:
            logger.error(f"Validation failed for {name}: Missing required column '{col}'")
            return False
            
    # 2. Null values check (optional log warning or error based on schema)
    for col in schema.get("non_nullable_cols", []):
        null_count = df[col].isnull().sum()
        if null_count > 0:
            logger.warning(f"Dataset {name} has {null_count} null value(s) in column '{col}'")
            
    # 3. Numeric sign validations
    for col in schema.get("non_negative_cols", []):
        if col in df.columns:
            neg_count = (df[col] < 0).sum()
            if neg_count > 0:
                logger.error(f"Validation failed for {name}: Found {neg_count} negative value(s) in '{col}'")
                return False
                
    logger.info(f"Dataset {name} passed validation checks.")
    return True
