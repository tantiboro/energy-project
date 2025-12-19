import streamlit as st
import pandas as pd
import numpy as np
import pickle
import os
from google.cloud import bigquery
from google.cloud import storage
from datetime import datetime, timedelta
import plotly.graph_objects as go
from dotenv import load_dotenv

# Load variables from .env file (if it exists)
load_dotenv()

# --- Config ---
PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "tanti-portfolio")
DATASET_ID = os.environ.get("DATASET_ID", "energy_data_prod")
TABLE_ID = os.environ.get("TABLE_ID", "hourly_load")
MODEL_BUCKET = os.environ.get("MODEL_BUCKET", "tanti-portfolio-model-bucket")
MODEL_FILENAME = "model.pkl"

# --- Functions ---


@st.cache_data(ttl=600)  # Cache data for 10 mins
def get_recent_data():
    """Fetches the latest 168 hours (1 week) of data, regardless of date."""
    client = bigquery.Client(project=PROJECT_ID)

    # 1. ROBUST QUERY: Get latest 168 rows, no matter how old they are
    query = f"""
        SELECT * FROM `{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}` 
        ORDER BY timestamp DESC 
        LIMIT 168
    """

    df = client.query(query).to_dataframe()

    # Safety Check: If DB is empty
    if df.empty:
        return pd.DataFrame()  # Return empty to handle gracefully later

    # 2. FLIP DATA: Sort Oldest -> Newest for the graph
    df = df.sort_values("timestamp", ascending=True)

    # 3. STALE DATA CHECK: Warn if data is > 24 hours old
    latest_timestamp = df["timestamp"].max()

    # Handle timezone awareness (EIA data is usually naive or UTC)
    if latest_timestamp.tzinfo is None:
        latest_timestamp = latest_timestamp.replace(
            tzinfo=pd.Timestamp.now(tz="UTC").tzinfo
        )

    now = pd.Timestamp.now(tz="UTC")
    hours_lag = (now - latest_timestamp).total_seconds() / 3600

    if hours_lag > 24:
        st.warning(
            f"⚠️ **Note:** Data is not live. Last update: {latest_timestamp} ({int(hours_lag / 24)} days ago)."
        )

    return df


@st.cache_resource
def load_model():
    """Downloads the model.pkl from GCS."""
    storage_client = storage.Client(project=PROJECT_ID)
    bucket = storage_client.bucket(MODEL_BUCKET)
    blob = bucket.blob(MODEL_FILENAME)

    local_path = "/tmp/model.pkl"
    blob.download_to_filename(local_path)

    with open(local_path, "rb") as f:
        model = pickle.load(f)
    return model


def create_future_features():
    """Generates the next 24 hours of timestamps for prediction."""
    start_time = datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(
        hours=1
    )
    future_dates = [start_time + timedelta(hours=x) for x in range(24)]

    df = pd.DataFrame({"timestamp": future_dates})

    # Re-create features
    df["hour"] = df["timestamp"].dt.hour
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["month"] = df["timestamp"].dt.month
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)

    return df


# --- Main App Layout ---

st.set_page_config(page_title="Smart-Energy", layout="wide")

st.title("⚡ Energy-Analytics: Energy Forecaster")
st.markdown(f"**Live Dashboard** | Project: `{PROJECT_ID}`")

# 1. Load Resources
with st.spinner("Fetching data and model..."):
    try:
        hist_df = get_recent_data()

        if hist_df.empty:
            st.error("❌ No data found in BigQuery. Please run the seeding script.")
            st.stop()

        model = load_model()

        # 2. Make Predictions
        future_df = create_future_features()
        features = ["hour", "dayofweek", "month", "hour_sin", "hour_cos"]
        future_df["predicted_demand"] = model.predict(future_df[features])

        st.success("Data & Model Loaded Successfully!")

    except Exception as e:
        st.error(f"Error loading resources: {e}")
        st.stop()

# 3. Key Metrics
col1, col2, col3 = st.columns(3)
current_demand = hist_df.iloc[-1]["demand_mwh"]
predicted_peak = future_df["predicted_demand"].max()
prediction_mean = future_df["predicted_demand"].mean()

col1.metric("Current Demand (Last Data Point)", f"{current_demand:,.0f} MW")
col2.metric("Forecasted Peak (Next 24h)", f"{predicted_peak:,.0f} MW")
col3.metric("Avg Forecasted Load", f"{prediction_mean:,.0f} MW")

# 4. Visualization (Plotly)
fig = go.Figure()

# Historical Line
fig.add_trace(
    go.Scatter(
        x=hist_df["timestamp"],
        y=hist_df["demand_mwh"],
        mode="lines",
        name="Actual History",
        line=dict(color="#1f77b4", width=2),
    )
)

# Forecast Line (Dashed)
fig.add_trace(
    go.Scatter(
        x=future_df["timestamp"],
        y=future_df["predicted_demand"],
        mode="lines",
        name="Forecast (AI)",
        line=dict(color="#ff7f0e", width=3, dash="dot"),
    )
)

fig.update_layout(
    title="Energy Demand: History + 24h Forecast",
    xaxis_title="Time",
    yaxis_title="Load (MW)",
    height=500,
    hovermode="x unified",
)

st.plotly_chart(fig, use_container_width=True)

# 5. Data Table
with st.expander("See Raw Forecast Data"):
    st.dataframe(future_df[["timestamp", "predicted_demand"]])
