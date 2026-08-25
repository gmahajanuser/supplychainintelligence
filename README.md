# AI-Powered Supply Chain Demand Forecasting & Inventory Optimization System

An end-to-end intelligence platform built to predict product demand, optimize inventory stock levels, prevent stockouts, detect anomalies, and perform supplier analysis.

## Business Problem
Retail and e-commerce companies face two key supply chain issues:
- **Overstocking**: Tying up capital in unsold inventory, causing storage fees and product obsolescence.
- **Stockouts**: Missing out on sales revenues and damaging customer loyalty due to unavailable items.

The main question solved is: **"How much of each product will we need in the future, and when should we reorder it?"**

## System Features
1. **Automated ETL Pipeline**: Extracts, cleans, and validates daily sales, inventory, and supplier logs.
2. **Forecasting Engine**: Baseline Moving Average, SARIMA, and Facebook/Meta Prophet. Automatically selects the best model per product.
3. **Inventory Optimizer**: Safety stock, reorder point (ROP), recommended stock, and stockout risk calculations.
4. **ABC/XYZ Segmentation Matrix**: Classifies products by annual consumption value and demand variability.
5. **Supplier Analytics**: Scoring based on lead times, unit costs, MOQs, and ratings.
6. **Scenario Simulator (What-If)**: Interactively adjust expected demand, lead times, and service levels to visualize optimization impact.

## Architecture
```text
Raw Sales Data (CSV) -> ETL Pipeline (Validation & Cleaning) -> Database (SQLite/PostgreSQL) -> Forecasting & Optimization Engines -> Streamlit Dashboard
```

## Tech Stack
- **Backend / Machine Learning**: Python 3.11, Scikit-learn, Statsmodels, Prophet, Pandas, NumPy
- **Database**: PostgreSQL (with SQLAlchemy SQLite automatic fallback)
- **UI / Visualization**: Streamlit, Plotly

## Quick Start Instructions

### 1. Environment Setup
Clone the repository and install dependencies:
```bash
pip install -r requirements.txt
```

Create a `.env` file from `.env.example`:
```bash
cp .env.example .env
```

### 2. Run the ETL Pipeline
Executes data generation, cleaning, validation, and database load:
```bash
python pipeline.py
```

### 3. Run the Forecasting Engine
Evaluates models, selects the best one per product, and generates 90-day demand predictions:
```bash
python src/forecasting.py
```

### 4. Start the Dashboard
Launches the interactive business intelligence dashboard:
```bash
streamlit run app.py
```

## Inventory Formulas
- **Safety Stock**:
  $$Safety\ Stock = Z \times \sigma \times \sqrt{LT}$$
- **Reorder Point (ROP)**:
  $$ROP = Lead\ Time\ Demand + Safety\ Stock$$
