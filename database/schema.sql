-- Schema for Supply Chain Intelligence Platform

-- Suppliers Table
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id VARCHAR(50) PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL,
    contact_email VARCHAR(100),
    lead_time_days INT NOT NULL,
    minimum_order_quantity INT NOT NULL,
    unit_cost DECIMAL(10, 2) NOT NULL,
    supplier_rating DECIMAL(3, 2)
);

-- Products Table
CREATE TABLE IF NOT EXISTS products (
    product_id VARCHAR(50) PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL,
    subcategory VARCHAR(50),
    price DECIMAL(10, 2) NOT NULL,
    cost DECIMAL(10, 2) NOT NULL,
    lead_time_days INT NOT NULL,
    minimum_order_quantity INT NOT NULL,
    supplier_id VARCHAR(50) REFERENCES suppliers(supplier_id),
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Sales Table
CREATE TABLE IF NOT EXISTS sales (
    sale_id VARCHAR(50) PRIMARY KEY,
    sale_date DATE NOT NULL,
    product_id VARCHAR(50) REFERENCES products(product_id),
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    discount DECIMAL(3, 2) DEFAULT 0.0,
    revenue DECIMAL(10, 2) NOT NULL,
    promotion_flag BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Inventory Table
CREATE TABLE IF NOT EXISTS inventory (
    inventory_id VARCHAR(50) PRIMARY KEY,
    inventory_date DATE NOT NULL,
    product_id VARCHAR(50) REFERENCES products(product_id),
    stock_quantity INT NOT NULL,
    reserved_quantity INT DEFAULT 0,
    damaged_quantity INT DEFAULT 0
);

-- Forecasts Table
CREATE TABLE IF NOT EXISTS forecasts (
    forecast_id VARCHAR(50) PRIMARY KEY,
    product_id VARCHAR(50) REFERENCES products(product_id),
    forecast_date DATE NOT NULL,
    model_name VARCHAR(50) NOT NULL,
    predicted_demand DECIMAL(10, 2) NOT NULL,
    lower_bound DECIMAL(10, 2),
    upper_bound DECIMAL(10, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Model Metrics Table
CREATE TABLE IF NOT EXISTS model_metrics (
    metric_id VARCHAR(50) PRIMARY KEY,
    product_id VARCHAR(50) REFERENCES products(product_id),
    model_name VARCHAR(50) NOT NULL,
    mae DECIMAL(10, 4),
    rmse DECIMAL(10, 4),
    mape DECIMAL(10, 4),
    training_date DATE NOT NULL
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_sales_product_date ON sales(product_id, sale_date);
CREATE INDEX IF NOT EXISTS idx_inventory_product_date ON inventory(product_id, inventory_date);
CREATE INDEX IF NOT EXISTS idx_forecasts_product_date ON forecasts(product_id, forecast_date);
