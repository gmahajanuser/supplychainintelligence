import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from src.database import engine
from src.inventory_optimization import InventoryOptimizationEngine
from src.kpi_calculator import calculate_kpis
from src.supplier_analysis import get_supplier_performance
from src.anomaly_detection import detect_sales_anomalies
from utils.logger import get_logger

logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Supply Chain Intelligence Platform",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling via markdown
st.markdown("""
<style>
    .metric-card {
        background-color: #1E293B;
        padding: 20px;
        border-radius: 12px;
        border: 1px solid #334155;
        text-align: center;
        box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1);
    }
    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    .metric-label {
        font-size: 0.875rem;
        color: #94A3B8;
        margin-top: 4px;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
</style>
""", unsafe_allow_html=True)

# Helper functions for fetching and caching data
@st.cache_data(ttl=600)
def load_products_list():
    with engine.connect() as conn:
        return pd.read_sql("SELECT DISTINCT product_id, product_name, category FROM products", conn)

@st.cache_data(ttl=600)
def load_all_categories():
    with engine.connect() as conn:
        res = pd.read_sql("SELECT DISTINCT category FROM products", conn)
        return res["category"].tolist()

@st.cache_data(ttl=300)
def load_kpis():
    return calculate_kpis()

@st.cache_data(ttl=300)
def load_optimization_data():
    engine_opt = InventoryOptimizationEngine()
    return engine_opt.get_inventory_optimization_data()

@st.cache_data(ttl=600)
def load_sales_data():
    with engine.connect() as conn:
        return pd.read_sql("""
            SELECT s.sale_date, s.product_id, p.product_name, p.category, s.quantity, s.revenue 
            FROM sales s 
            JOIN products p ON s.product_id = p.product_id
        """, conn)

# Sidebar Navigation
st.sidebar.image("https://img.icons8.com/color/96/000000/shipping-container.png", width=70)
st.sidebar.title("Supply Chain Intelligence")
st.sidebar.markdown("*AI-Powered Demand Forecasting & Optimization*")
st.sidebar.divider()

page = st.sidebar.radio(
    "Navigation Menu",
    [
        "Executive Dashboard",
        "Demand Forecast",
        "Inventory Optimization",
        "Stockout & Overstock",
        "Model Performance",
        "Supplier Analysis",
        "ABC / XYZ Analysis",
        "What-If Simulator"
    ]
)

st.sidebar.divider()
st.sidebar.info("Database Mode: SQLite")

# Load datasets
products_df = load_products_list()
categories = load_all_categories()
kpis = load_kpis()
opt_df = load_optimization_data()
sales_df = load_sales_data()

# Global Alerts Banner
st.sidebar.subheader("Alert Center")
if kpis["stockout_risk_products"] > 0:
    st.sidebar.error(f"🚨 {kpis['stockout_risk_products']} products are at critical stockout risk.")
if kpis["reorder_required"] > 0:
    st.sidebar.warning(f"⚠️ {kpis['reorder_required']} products require reordering.")
if kpis["overstock_products"] > 0:
    st.sidebar.info(f"📦 {kpis['overstock_products']} products have excess inventory.")

# ----------------- PAGE 1: EXECUTIVE DASHBOARD -----------------
if page == "Executive Dashboard":
    st.title("Executive Supply Chain Dashboard")
    st.markdown("Real-time view of inventory health, forecasted demands, and risk factors.")
    
    # KPI Grid
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{kpis['total_products']}</div>
            <div class="metric-label">Active Products</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">${kpis['total_revenue']:,.2f}</div>
            <div class="metric-label">Total Revenue</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">${kpis['inventory_value']:,.2f}</div>
            <div class="metric-label">Inventory Asset Value</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{kpis['forecast_accuracy']}%</div>
            <div class="metric-label">Forecast Accuracy</div>
        </div>
        """, unsafe_allow_html=True)
        
    st.write("")
    
    col_l, col_r = st.columns(2)
    with col_l:
        st.subheader("Sales and Demand Trend")
        sales_df["sale_date"] = pd.to_datetime(sales_df["sale_date"])
        daily_sales = sales_df.groupby("sale_date")["quantity"].sum().reset_index()
        fig_trend = px.line(daily_sales, x="sale_date", y="quantity", title="Daily Units Demanded (Historical)")
        fig_trend.update_layout(template="plotly_dark", height=320)
        st.plotly_chart(fig_trend, use_container_width=True)
        
    with col_r:
        st.subheader("Revenue by Product Category")
        cat_rev = sales_df.groupby("category")["revenue"].sum().reset_index()
        fig_pie = px.pie(cat_rev, values="revenue", names="category", hole=0.4, title="Revenue Share")
        fig_pie.update_layout(template="plotly_dark", height=320)
        st.plotly_chart(fig_pie, use_container_width=True)
        
    # Bottom section: Recent anomalies or quick tables
    st.subheader("Sales Anomalies Detected (Recent)")
    anomalies = detect_sales_anomalies()
    if not anomalies.empty:
        st.dataframe(
            anomalies[["sale_date", "product_id", "product_name", "quantity", "daily_mean", "z_score"]].head(8),
            use_container_width=True
        )
    else:
        st.info("No sales anomalies detected in recent history.")

# ----------------- PAGE 2: DEMAND FORECAST -----------------
elif page == "Demand Forecast":
    st.title("Demand Forecasting Engine")
    
    # Filters
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        cat_select = st.selectbox("Category Filter", ["All"] + categories)
    with col_f2:
        if cat_select != "All":
            filtered_p = products_df[products_df["category"] == cat_select]
        else:
            filtered_p = products_df
        prod_select = st.selectbox(
            "Select Product",
            filtered_p["product_id"] + " - " + filtered_p["product_name"]
        )
        prod_id = prod_select.split(" - ")[0]
        
    # Get model info
    with engine.connect() as conn:
        metrics_df = pd.read_sql(f"SELECT * FROM model_metrics WHERE product_id = '{prod_id}'", conn)
        fcst_df = pd.read_sql(f"SELECT * FROM forecasts WHERE product_id = '{prod_id}' ORDER BY forecast_date", conn)
        
    if not metrics_df.empty:
        met = metrics_df.iloc[0]
        st.success(f"Best Model Selected: **{met['model_name']}** | MAE: {met['mae']:.2f} | RMSE: {met['rmse']:.2f} | MAPE: {met['mape']:.2%}")
    else:
        st.warning("No model evaluations saved for this product yet.")
        
    # Forecast Plot
    if not fcst_df.empty:
        # Load historical daily sales
        hist_query = f"SELECT sale_date, SUM(quantity) as quantity FROM sales WHERE product_id = '{prod_id}' GROUP BY sale_date ORDER BY sale_date"
        with engine.connect() as conn:
            hist_df = pd.read_sql(hist_query, conn)
            
        hist_df["sale_date"] = pd.to_datetime(hist_df["sale_date"])
        fcst_df["forecast_date"] = pd.to_datetime(fcst_df["forecast_date"])
        
        # Build interactive Plotly chart
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist_df["sale_date"], y=hist_df["quantity"], name="Historical Demand", line_color="#3B82F6"))
        fig.add_trace(go.Scatter(x=fcst_df["forecast_date"], y=fcst_df["predicted_demand"], name="Forecasted Demand", line_color="#10B981", line_dash="dash"))
        fig.add_trace(go.Scatter(
            x=pd.concat([fcst_df["forecast_date"], fcst_df["forecast_date"][::-1]]),
            y=pd.concat([fcst_df["upper_bound"], fcst_df["lower_bound"][::-1]]),
            fill='toself',
            fillcolor='rgba(16, 185, 129, 0.15)',
            line=dict(color='rgba(255,255,255,0)'),
            name="Confidence Interval"
        ))
        
        fig.update_layout(title="Historical and Forecasted Demand Chart", template="plotly_dark", height=450)
        st.plotly_chart(fig, use_container_width=True)
        
        # Download Forecast
        csv = fcst_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Download Forecast CSV",
            data=csv,
            file_name=f"forecast_{prod_id}.csv",
            mime="text/csv"
        )
    else:
        st.info("No forecast predictions found for this product.")

# ----------------- PAGE 3: INVENTORY OPTIMIZATION -----------------
elif page == "Inventory Optimization":
    st.title("Inventory Optimization Engine")
    
    # Filter by Reorder status
    status_filter = st.selectbox("Filter Inventory Status", ["All", "REORDER REQUIRED", "NORMAL", "EXCESS", "SEVERE OVERSTOCK"])
    
    display_df = opt_df.copy()
    if status_filter != "All":
        display_df = display_df[display_df["inventory_status"] == status_filter]
        
    st.dataframe(
        display_df[[
            "product_id", "product_name", "category", "stock_quantity", 
            "avg_forecasted_daily_demand", "safety_stock", "reorder_point", 
            "recommended_order", "inventory_status"
        ]],
        use_container_width=True
    )
    
    # Download report
    csv = display_df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="Download Optimization Report CSV",
        data=csv,
        file_name="inventory_optimization_report.csv",
        mime="text/csv"
    )

# ----------------- PAGE 4: STOCKOUT & OVERSTOCK -----------------
elif page == "Stockout & Overstock":
    st.title("Stockout Risk & Overstock Report")
    
    tab1, tab2 = st.tabs(["Stockout Risk", "Overstock Analysis"])
    
    with tab1:
        st.subheader("Critical Stockout Risk Alerts")
        stockout_df = opt_df[opt_df["stockout_risk"].isin(["CRITICAL", "HIGH", "MEDIUM"])].sort_values(by="days_until_stockout")
        st.dataframe(
            stockout_df[[
                "product_id", "product_name", "stock_quantity", 
                "avg_forecasted_daily_demand", "days_until_stockout", 
                "stockout_risk", "recommended_order"
            ]],
            use_container_width=True
        )
        
    with tab2:
        st.subheader("Excess & Overstock Assets")
        overstock_df = opt_df[opt_df["inventory_status"].isin(["EXCESS", "SEVERE OVERSTOCK"])].sort_values(by="excess_inventory_value", ascending=False)
        st.dataframe(
            overstock_df[[
                "product_id", "product_name", "stock_quantity", 
                "recommended_stock", "excess_units", "excess_inventory_value", 
                "inventory_status"
            ]],
            use_container_width=True
        )

# ----------------- PAGE 5: MODEL PERFORMANCE -----------------
elif page == "Model Performance":
    st.title("Forecasting Models Performance Comparison")
    
    with engine.connect() as conn:
        metrics = pd.read_sql("SELECT * FROM model_metrics", conn)
        
    if not metrics.empty:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Best Model Distribution")
            fig = px.histogram(metrics, x="model_name", title="Forecast Models Selection Count", color="model_name")
            fig.update_layout(template="plotly_dark", height=350)
            st.plotly_chart(fig, use_container_width=True)
            
        with col2:
            st.subheader("Average MAPE by Model")
            avg_mape_df = metrics.groupby("model_name")["mape"].mean().reset_index()
            fig2 = px.bar(avg_mape_df, x="model_name", y="mape", title="Average Mean Absolute Percentage Error")
            fig2.update_layout(template="plotly_dark", height=350)
            st.plotly_chart(fig2, use_container_width=True)
            
        st.subheader("Product Model Details")
        st.dataframe(metrics, use_container_width=True)
    else:
        st.warning("No forecasting metrics stored in database yet.")

# ----------------- PAGE 6: SUPPLIER ANALYSIS -----------------
elif page == "Supplier Analysis":
    st.title("Supplier Performance & Comparison Analytics")
    
    supp_df = get_supplier_performance()
    if not supp_df.empty:
        fig_supp = px.bar(
            supp_df, 
            x="supplier_name", 
            y="performance_score", 
            color="supplier_rating",
            title="Supplier Performance Scores"
        )
        fig_supp.update_layout(template="plotly_dark", height=350)
        st.plotly_chart(fig_supp, use_container_width=True)
        
        st.subheader("Supplier Catalog Data")
        st.dataframe(supp_df, use_container_width=True)
    else:
        st.info("No supplier data loaded.")

# ----------------- PAGE 7: ABC / XYZ ANALYSIS -----------------
elif page == "ABC / XYZ Analysis":
    st.title("ABC / XYZ Inventory Segmentation")
    st.markdown("Classifies products on Annual Consumption Value (ABC) and Demand Variability (XYZ).")
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("ABC Value Share")
        abc_cnt = opt_df.groupby("abc_class")["product_id"].count().reset_index()
        fig_abc = px.pie(abc_cnt, values="product_id", names="abc_class", title="ABC Class Distribution")
        fig_abc.update_layout(template="plotly_dark", height=350)
        st.plotly_chart(fig_abc, use_container_width=True)
        
    with col2:
        st.subheader("XYZ Variability Distribution")
        xyz_cnt = opt_df.groupby("xyz_class")["product_id"].count().reset_index()
        fig_xyz = px.pie(xyz_cnt, values="product_id", names="xyz_class", title="XYZ Class Distribution")
        fig_xyz.update_layout(template="plotly_dark", height=350)
        st.plotly_chart(fig_xyz, use_container_width=True)
        
    st.subheader("Matrix Segmentation Details")
    st.dataframe(
        opt_df[["product_id", "product_name", "category", "abc_class", "xyz_class", "combined_class", "annual_consumption_value", "cv_demand"]],
        use_container_width=True
    )

# ----------------- PAGE 8: WHAT-IF SIMULATOR -----------------
elif page == "What-If Simulator":
    st.title("Interactive What-If Scenario Simulator")
    
    sim_prod = st.selectbox("Select Product to Simulate", opt_df["product_id"] + " - " + opt_df["product_name"])
    pid = sim_prod.split(" - ")[0]
    
    prod_row = opt_df[opt_df["product_id"] == pid].iloc[0]
    
    st.sidebar.subheader("Simulation Controls")
    demand_change = st.sidebar.slider("Expected Demand Change %", -50, 100, 0, step=5)
    lead_time_change = st.sidebar.slider("Lead Time Change (Days)", -5, 10, 0)
    service_lvl = st.sidebar.selectbox("Service Level Select", [0.90, 0.95, 0.99], index=1)
    
    # Current vs Simulated Calculations
    orig_demand = prod_row["avg_forecasted_daily_demand"]
    sim_demand = orig_demand * (1.0 + (demand_change / 100.0))
    
    orig_lt = prod_row["lead_time_days"]
    sim_lt = max(1, orig_lt + lead_time_change)
    
    z_map = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}
    z_val = z_map[service_lvl]
    std_dev = prod_row["std_daily_demand"]
    
    orig_ss = prod_row["safety_stock"]
    sim_ss = int(round(z_val * std_dev * np.sqrt(sim_lt)))
    
    orig_rop = prod_row["reorder_point"]
    sim_rop = int(round(sim_demand * sim_lt + sim_ss))
    
    st.markdown(f"### Simulation results for: **{prod_row['product_name']}**")
    
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Baseline Metrics")
        st.write(f"- Daily Demand: **{orig_demand:.2f}** units/day")
        st.write(f"- Supplier Lead Time: **{orig_lt}** days")
        st.write(f"- Safety Stock: **{orig_ss}** units")
        st.write(f"- Reorder Point (ROP): **{orig_rop}** units")
        
    with col2:
        st.markdown("#### Simulated Metrics")
        st.write(f"- Simulated Daily Demand: **{sim_demand:.2f}** units/day")
        st.write(f"- Simulated Lead Time: **{sim_lt}** days")
        st.write(f"- Simulated Safety Stock: **{sim_ss}** units")
        st.write(f"- Simulated Reorder Point (ROP): **{sim_rop}** units")
