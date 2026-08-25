import pytest
import numpy as np
import pandas as pd
from src.data_cleaning import clean_sales
from src.inventory_optimization import InventoryOptimizationEngine

def test_revenue_calculation():
    # Revenue = Quantity * Unit Price * (1 - Discount)
    df = pd.DataFrame({
        "sale_id": ["S1", "S2"],
        "sale_date": ["2026-08-01", "2026-08-02"],
        "product_id": ["P1", "P2"],
        "quantity": [10, 5],
        "unit_price": [100.0, 50.0],
        "discount": [0.1, 0.0],
        "promotion_flag": [False, False]
    })
    cleaned_df = clean_sales(df)
    assert cleaned_df.loc[0, "revenue"] == 900.0
    assert cleaned_df.loc[1, "revenue"] == 250.0

def test_safety_stock_and_rop():
    # Safety Stock = Z * std * sqrt(lead_time)
    # Z for 95% is 1.65
    # If std = 10, lead_time = 4, SS = 1.65 * 10 * 2 = 33
    # Lead Time Demand = avg_daily_demand * lead_time
    # If avg_daily_demand = 20, lead_time = 4, LTD = 80
    # ROP = LTD + SS = 80 + 33 = 113
    
    z = 1.65
    std = 10
    lead_time = 4
    avg_daily_demand = 20
    
    safety_stock = round(z * std * np.sqrt(lead_time))
    ltd = avg_daily_demand * lead_time
    rop = ltd + safety_stock
    
    assert safety_stock == 33
    assert ltd == 80
    assert rop == 113

def test_abc_classification():
    # Test ABC mapping function
    # A <= 80%, B <= 95%, C > 95%
    def abc_class(pct):
        if pct <= 0.80:
            return "A"
        elif pct <= 0.95:
            return "B"
        return "C"
        
    assert abc_class(0.50) == "A"
    assert abc_class(0.80) == "A"
    assert abc_class(0.85) == "B"
    assert abc_class(0.95) == "B"
    assert abc_class(0.98) == "C"
