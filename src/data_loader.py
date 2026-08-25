import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config import DATA_RAW_DIR
from utils.logger import get_logger

logger = get_logger(__name__)

def generate_synthetic_data(num_products: int = 50, days: int = 730):
    """Generates realistic synthetic data for suppliers, products, sales, and inventory."""
    logger.info(f"Generating synthetic data: {num_products} products, {days} days of history.")
    
    np.random.seed(42)
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days)
    
    # 1. Suppliers
    suppliers_data = []
    num_suppliers = 10
    for i in range(1, num_suppliers + 1):
        suppliers_data.append({
            "supplier_id": f"SUP_{i:03d}",
            "supplier_name": f"Supplier {chr(64 + i)} Corp",
            "contact_email": f"info@supplier{chr(96 + i)}.com",
            "lead_time_days": int(np.random.choice([3, 5, 7, 10, 14, 21])),
            "minimum_order_quantity": int(np.random.choice([10, 50, 100, 200])),
            "unit_cost": round(float(np.random.uniform(5.0, 100.0)), 2),
            "supplier_rating": round(float(np.random.uniform(3.5, 5.0)), 2)
        })
    df_suppliers = pd.DataFrame(suppliers_data)
    df_suppliers.to_csv(os.path.join(DATA_RAW_DIR, "suppliers.csv"), index=False)
    
    # 2. Products
    categories = {
        "Electronics": ["Laptops", "Mice", "Keyboards", "Monitors", "Cables"],
        "Office Supplies": ["Pens", "Notebooks", "Binders", "Paper", "Desk Organizers"],
        "Apparel": ["Shirts", "Hoodies", "Socks", "Caps", "Backpacks"],
        "Home & Kitchen": ["Mugs", "Blenders", "Toasters", "Kettles", "Utensils"],
        "Fitness": ["Dumbbells", "Yoga Mats", "Resistance Bands", "Jump Ropes", "Water Bottles"]
    }
    
    products_data = []
    for i in range(1, num_products + 1):
        cat = np.random.choice(list(categories.keys()))
        subcat = np.random.choice(categories[cat])
        supplier = np.random.choice(suppliers_data)
        
        # Cost and markup
        cost = round(float(np.random.uniform(2.0, 150.0)), 2)
        markup = np.random.uniform(1.3, 2.5)
        price = round(cost * markup, 2)
        
        products_data.append({
            "product_id": f"PROD_{i:03d}",
            "product_name": f"{subcat[:-1] if subcat.endswith('s') else subcat} {i:03d}",
            "category": cat,
            "subcategory": subcat,
            "price": price,
            "cost": cost,
            "lead_time_days": supplier["lead_time_days"],
            "minimum_order_quantity": supplier["minimum_order_quantity"],
            "supplier_id": supplier["supplier_id"],
            "active": True,
            "created_at": datetime.now() - timedelta(days=days + 30)
        })
    df_products = pd.DataFrame(products_data)
    df_products.to_csv(os.path.join(DATA_RAW_DIR, "products.csv"), index=False)
    
    # 3. Sales & Inventory
    sales_data = []
    inventory_data = []
    
    date_range = [start_date + timedelta(days=x) for x in range(days)]
    
    for prod in products_data:
        prod_id = prod["product_id"]
        price = prod["price"]
        
        # Base daily demand depends on product category/price
        base_demand = np.random.choice([2, 5, 10, 20, 50])
        # Add random scaling factor for fast/slow moving
        scale_factor = np.random.uniform(0.5, 2.0)
        base_demand = max(1, int(base_demand * scale_factor))
        
        # Establish seasonal/trend components
        trend = np.random.uniform(-0.05, 0.15)  # yearly growth rate
        
        # Tracking running inventory level
        current_stock = int(base_demand * prod["lead_time_days"] * 3) # start with 3x lead time demand
        
        for idx, current_date in enumerate(date_range):
            # 1. Day of week effect (higher on weekends/Fridays)
            day_of_week = current_date.weekday()
            dow_multiplier = 1.3 if day_of_week >= 4 else 0.8
            
            # 2. Month of year effect (higher in Q4)
            month = current_date.month
            month_multiplier = 1.4 if month in [11, 12] else (1.1 if month in [6, 7] else 0.9)
            
            # 3. Trend multiplier
            year_idx = idx / 365.0
            trend_multiplier = 1.0 + (trend * year_idx)
            
            # 4. Promotions (random spikes, 2% chance)
            promo_flag = np.random.random() < 0.02
            promo_multiplier = np.random.uniform(2.0, 4.0) if promo_flag else 1.0
            
            # Holiday spikes (Black Friday, Christmas)
            is_holiday = (month == 11 and current_date.day >= 23 and current_date.day <= 28) or (month == 12 and current_date.day >= 18 and current_date.day <= 25)
            holiday_multiplier = np.random.uniform(1.8, 3.5) if is_holiday else 1.0
            
            # Combine demand factors
            expected_demand = base_demand * dow_multiplier * month_multiplier * trend_multiplier * promo_multiplier * holiday_multiplier
            
            # Actual quantity (Poisson distribution to represent count data)
            quantity = int(np.random.poisson(max(0.1, expected_demand)))
            
            # If slow moving, a lot of zero demand days
            if base_demand < 5 and np.random.random() < 0.4:
                quantity = 0
                
            # Sales Transaction
            if quantity > 0:
                # Discount (random promotions)
                discount = round(float(np.random.choice([0.0, 0.0, 0.0, 0.1, 0.2])), 2) if promo_flag else 0.0
                revenue = round(quantity * price * (1.0 - discount), 2)
                
                # Check stockout constraint (we can't sell more than we have)
                actual_sold = min(quantity, current_stock)
                if actual_sold > 0:
                    sales_data.append({
                        "sale_id": f"SALE_{prod_id}_{idx}",
                        "sale_date": current_date,
                        "product_id": prod_id,
                        "quantity": actual_sold,
                        "unit_price": price,
                        "discount": discount,
                        "revenue": round(actual_sold * price * (1.0 - discount), 2),
                        "promotion_flag": promo_flag,
                        "created_at": datetime.combine(current_date, datetime.min.time())
                    })
                    current_stock -= actual_sold
            
            # Inventory log
            # Simulate reorder arrives
            # Let's say if stock drops below 1.5x lead time demand, we order MOQ
            lead_time_demand = (base_demand * prod["lead_time_days"])
            if current_stock < lead_time_demand * 1.5:
                # Order placed. Arrives after lead_time_days
                # For simplified synthetic data generation, let's just add it directly in the future
                # or simulate immediate arrival of order placed days ago.
                # To simulate, we just add the MOQ with a probability representing arrival
                if np.random.random() < 0.2: # Simple arrival probability
                    current_stock += prod["minimum_order_quantity"]
            
            # Small damage/reservation simulation
            reserved = int(np.random.choice([0, 0, 0, 1, 2, 5]))
            damaged = int(np.random.choice([0, 0, 0, 0, 0, 1]))
            
            inventory_data.append({
                "inventory_id": f"INV_{prod_id}_{idx}",
                "inventory_date": current_date,
                "product_id": prod_id,
                "stock_quantity": current_stock,
                "reserved_quantity": reserved,
                "damaged_quantity": damaged
            })
            
    df_sales = pd.DataFrame(sales_data)
    df_inventory = pd.DataFrame(inventory_data)
    
    df_sales.to_csv(os.path.join(DATA_RAW_DIR, "sales.csv"), index=False)
    df_inventory.to_csv(os.path.join(DATA_RAW_DIR, "inventory.csv"), index=False)
    
    logger.info("Synthetic raw CSV files created successfully in data/raw/")
    return True
