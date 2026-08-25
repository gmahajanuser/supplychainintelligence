import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import text
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.statespace.sarimax import SARIMAX
from utils.logger import get_logger
from src.database import engine, get_db_session

# Optional import of Prophet to handle environment issues gracefully
try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except ImportError:
    PROPHET_AVAILABLE = False

logger = get_logger(__name__)

def safe_mape(y_true, y_pred):
    """Calculates Mean Absolute Percentage Error safely handling zero values."""
    y_true = np.array(y_true)
    y_pred = np.array(y_pred)
    mask = y_true != 0
    if not np.any(mask):
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])))

class ForecastingEngine:
    def __init__(self, forecast_horizon: int = 90):
        self.forecast_horizon = forecast_horizon
        
    def load_historical_sales(self, product_id: str) -> pd.DataFrame:
        """Loads historical daily sales for a product from the database."""
        query = f"""
            SELECT sale_date, SUM(quantity) as quantity 
            FROM sales 
            WHERE product_id = '{product_id}'
            GROUP BY sale_date
            ORDER BY sale_date
        """
        with engine.connect() as conn:
            df = pd.read_sql(query, conn)
            
        if df.empty:
            return df
            
        df["sale_date"] = pd.to_datetime(df["sale_date"])
        df.set_index("sale_date", inplace=True)
        # Resample to daily to fill in missing days with 0 demand
        df = df.resample("D").sum().fillna(0)
        return df

    def train_baseline_ma(self, df_train: pd.DataFrame, df_test: pd.DataFrame, window: int = 7):
        """Train and evaluate baseline moving average model."""
        history = list(df_train["quantity"].values)
        predictions = []
        
        for i in range(len(df_test)):
            # Predict mean of last 'window' values
            pred = np.mean(history[-window:]) if len(history) >= window else np.mean(history)
            predictions.append(max(0.0, float(pred)))
            history.append(df_test["quantity"].values[i])
            
        return predictions

    def train_sarima(self, df_train: pd.DataFrame, df_test: pd.DataFrame, order=(1, 1, 1), seasonal_order=(0, 1, 1, 7)):
        """Train and evaluate SARIMA model."""
        try:
            model = SARIMAX(
                df_train["quantity"],
                order=order,
                seasonal_order=seasonal_order,
                enforce_stationarity=False,
                enforce_invertibility=False
            )
            model_fit = model.fit(disp=False)
            predictions = model_fit.forecast(steps=len(df_test))
            return [max(0.0, float(x)) for x in predictions]
        except Exception as e:
            logger.warning(f"SARIMA training failed: {e}. Falling back to Moving Average.")
            return self.train_baseline_ma(df_train, df_test, window=7)

    def train_prophet(self, df_train: pd.DataFrame, df_test: pd.DataFrame):
        """Train and evaluate Meta Prophet model."""
        if not PROPHET_AVAILABLE:
            logger.warning("Prophet not installed. Falling back to Moving Average.")
            return self.train_baseline_ma(df_train, df_test, window=7)
            
        try:
            # Format dataframe for Prophet
            m_df = df_train.reset_index().rename(columns={"sale_date": "ds", "quantity": "y"})
            m_df["ds"] = m_df["ds"].dt.tz_localize(None)
            
            model = Prophet(yearly_seasonality=True, weekly_seasonality=True, daily_seasonality=False)
            model.fit(m_df)
            
            future = model.make_future_dataframe(periods=len(df_test), freq="D")
            forecast = model.predict(future)
            
            # Extract test predictions
            predictions = forecast.iloc[-len(df_test):]["yhat"].values
            return [max(0.0, float(x)) for x in predictions]
        except Exception as e:
            logger.warning(f"Prophet training failed: {e}. Falling back to Moving Average.")
            return self.train_baseline_ma(df_train, df_test, window=7)

    def evaluate_models(self, product_id: str):
        """Splits historical data and evaluates all three models."""
        df = self.load_historical_sales(product_id)
        if len(df) < 30:
            logger.warning(f"Product {product_id} has insufficient history ({len(df)} days) for forecasting.")
            return None
            
        # 80/20 Chronological train/test split
        split_idx = int(len(df) * 0.8)
        df_train = df.iloc[:split_idx]
        df_test = df.iloc[split_idx:]
        
        y_true = df_test["quantity"].values
        
        # 1. Baseline (7-Day MA)
        pred_ma = self.train_baseline_ma(df_train, df_test, window=7)
        metrics_ma = self.calculate_metrics(y_true, pred_ma)
        
        # 2. SARIMA
        pred_sarima = self.train_sarima(df_train, df_test)
        metrics_sarima = self.calculate_metrics(y_true, pred_sarima)
        
        # 3. Prophet
        pred_prophet = self.train_prophet(df_train, df_test)
        metrics_prophet = self.calculate_metrics(y_true, pred_prophet)
        
        results = {
            "Moving_Average": metrics_ma,
            "SARIMA": metrics_sarima,
            "Prophet": metrics_prophet
        }
        
        # Select best model based on lowest MAPE (or RMSE if MAPE is equivalent)
        best_model = min(results, key=lambda k: results[k]["mape"])
        
        return {
            "results": results,
            "best_model": best_model,
            "best_metrics": results[best_model]
        }

    def calculate_metrics(self, y_true, y_pred):
        return {
            "mae": float(mean_absolute_error(y_true, y_pred)),
            "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
            "mape": safe_mape(y_true, y_pred)
        }

    def generate_and_save_forecasts(self):
        """Runs evaluation and saves forecasts & metrics for all active products."""
        logger.info("Generating and saving forecasts...")
        
        # Get active products list
        with engine.connect() as conn:
            products_df = pd.read_sql("SELECT product_id FROM products WHERE active = 1", conn)
            
        product_ids = products_df["product_id"].tolist()
        
        forecast_rows = []
        metric_rows = []
        today_str = datetime.now().strftime("%Y-%m-%d")
        
        for pid in product_ids:
            eval_res = self.evaluate_models(pid)
            if not eval_res:
                continue
                
            best_model = eval_res["best_model"]
            best_metrics = eval_res["best_metrics"]
            
            logger.info(f"Product {pid}: Best model is {best_model} (MAPE: {best_metrics['mape']:.2%})")
            
            # Save metrics
            metric_rows.append({
                "metric_id": f"METRIC_{pid}_{today_str}",
                "product_id": pid,
                "model_name": best_model,
                "mae": best_metrics["mae"],
                "rmse": best_metrics["rmse"],
                "mape": best_metrics["mape"],
                "training_date": datetime.now().date()
            })
            
            # Generate future predictions using the best model
            df = self.load_historical_sales(pid)
            future_dates = [df.index[-1].date() + timedelta(days=x) for x in range(1, self.forecast_horizon + 1)]
            
            # Generate forecasts
            if best_model == "Prophet" and PROPHET_AVAILABLE:
                m_df = df.reset_index().rename(columns={"sale_date": "ds", "quantity": "y"})
                m_df["ds"] = m_df["ds"].dt.tz_localize(None)
                model = Prophet(yearly_seasonality=True, weekly_seasonality=True, daily_seasonality=False)
                model.fit(m_df)
                future = model.make_future_dataframe(periods=self.forecast_horizon, freq="D")
                forecast = model.predict(future).iloc[-self.forecast_horizon:]
                
                preds = [max(0.0, float(x)) for x in forecast["yhat"].values]
                lower = [max(0.0, float(x)) for x in forecast["yhat_lower"].values]
                upper = [max(0.0, float(x)) for x in forecast["yhat_upper"].values]
            elif best_model == "SARIMA":
                model = SARIMAX(df["quantity"], order=(1,1,1), seasonal_order=(0,1,1,7), enforce_stationarity=False)
                model_fit = model.fit(disp=False)
                # get predictions and confidence intervals
                res = model_fit.get_forecast(steps=self.forecast_horizon)
                preds = [max(0.0, float(x)) for x in res.predicted_mean]
                conf = res.conf_int()
                lower = [max(0.0, float(x)) for x in conf.iloc[:, 0]]
                upper = [max(0.0, float(x)) for x in conf.iloc[:, 1]]
            else: # Moving Average
                # Simple roll-forward MA prediction
                history = list(df["quantity"].values)
                preds = []
                for _ in range(self.forecast_horizon):
                    pred = np.mean(history[-7:])
                    preds.append(max(0.0, float(pred)))
                    history.append(pred)
                lower = [max(0.0, float(p * 0.8)) for p in preds]
                upper = [max(0.0, float(p * 1.2)) for p in preds]
                
            for idx, f_date in enumerate(future_dates):
                forecast_rows.append({
                    "forecast_id": f"FCST_{pid}_{f_date.strftime('%Y-%m-%d')}",
                    "product_id": pid,
                    "forecast_date": f_date,
                    "model_name": best_model,
                    "predicted_demand": preds[idx],
                    "lower_bound": lower[idx],
                    "upper_bound": upper[idx],
                    "created_at": datetime.now()
                })
                
        # Write back to DB
        df_forecasts_new = pd.DataFrame(forecast_rows)
        df_metrics_new = pd.DataFrame(metric_rows)
        
        with engine.begin() as conn:
            if not df_forecasts_new.empty:
                df_forecasts_new.to_sql("forecasts", con=conn, if_exists="replace", index=False)
            if not df_metrics_new.empty:
                df_metrics_new.to_sql("model_metrics", con=conn, if_exists="replace", index=False)
                
        logger.info("Forecasting and metrics successfully updated in database.")
        return True

if __name__ == "__main__":
    fe = ForecastingEngine()
    fe.generate_and_save_forecasts()
