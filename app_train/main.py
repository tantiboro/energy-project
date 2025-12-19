import functions_framework
import pandas as pd
import os
import pickle
import numpy as np
from google.cloud import bigquery
from google.cloud import storage
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

# --- Global Variables ---
PROJECT_ID = os.environ.get("GCP_PROJECT_ID")
TABLE_ID = os.environ.get("TABLE_ID")
MODEL_BUCKET = os.environ.get("MODEL_BUCKET")
MODEL_FILENAME = "model.pkl"
METRICS_FILENAME = "metrics.json"  # To track who won


def query_data():
    client = bigquery.Client(project=PROJECT_ID)
    # Fetch data sorted by time
    sql = f"""
    SELECT timestamp, demand_mwh
    FROM `{TABLE_ID}`
    ORDER BY timestamp ASC
    """
    return client.query(sql).to_dataframe()


def feature_engineering(df):
    """Creates features for ML models."""
    df["hour"] = df["timestamp"].dt.hour
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["month"] = df["timestamp"].dt.month

    # Simple cyclical encoding (Optional but helps linear models)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)

    features = ["hour", "dayofweek", "month", "hour_sin", "hour_cos"]
    return df[features], df["demand_mwh"]


def run_model_tournament(df):
    """
    Trains multiple models and selects the best one based on MAE.
    Uses Time-Series Split (Train on past, Test on recent).
    """
    print("Starting Model Tournament...")

    # 1. Time-Series Split (Last 20% is validation)
    split_index = int(len(df) * 0.8)
    train_df = df.iloc[:split_index]
    test_df = df.iloc[split_index:]

    X_train, y_train = feature_engineering(train_df)
    X_test, y_test = feature_engineering(test_df)

    # 2. Define Candidates
    candidates = {
        "Linear_Regression": LinearRegression(),
        "Random_Forest": RandomForestRegressor(
            n_estimators=50, max_depth=10, random_state=42
        ),
        "Gradient_Boosting": GradientBoostingRegressor(
            n_estimators=50, max_depth=5, random_state=42
        ),
    }

    best_name = None
    best_model = None
    best_score = float("inf")
    results = {}

    # 3. The Fight
    for name, model in candidates.items():
        # Train
        model.fit(X_train, y_train)

        # Predict
        preds = model.predict(X_test)

        # Evaluate (MAE)
        mae = mean_absolute_error(y_test, preds)
        results[name] = round(mae, 2)
        print(f"Model: {name} | MAE: {mae:.2f}")

        # Update Winner
        if mae < best_score:
            best_score = mae
            best_name = name
            best_model = model

    print(f"🏆 Winner: {best_name} with MAE {best_score}")

    # 4. Final Retrain (Optional: Retrain winner on ALL data)
    # Ideally, you retrain the best architecture on the full dataset before saving
    X_full, y_full = feature_engineering(df)
    best_model.fit(X_full, y_full)

    return best_model, best_name, results


def save_artifacts_to_gcs(model, metrics):
    """Saves the model .pkl and a metrics .json file."""
    storage_client = storage.Client()
    bucket = storage_client.bucket(MODEL_BUCKET)

    # Save Model
    blob_model = bucket.blob(MODEL_FILENAME)
    with blob_model.open("wb") as f:
        pickle.dump(model, f)

    # Save Metrics (So you can see who won later)
    blob_metrics = bucket.blob(METRICS_FILENAME)
    with blob_metrics.open("w") as f:
        import json

        json.dump(metrics, f)

    print("Artifacts uploaded to GCS.")


@functions_framework.http
def train_model_entry_point(request):
    try:
        df = query_data()
        if len(df) < 50:  # Need enough rows to split
            return "Not enough data to train yet.", 200

        best_model, best_name, results = run_model_tournament(df)

        # Save info
        final_metrics = {"winner": best_name, "all_scores_mae": results}

        save_artifacts_to_gcs(best_model, final_metrics)

        return f"Tournament Complete. Winner: {best_name}", 200

    except Exception as e:
        print(f"Error: {e}")
        return f"Error: {e}", 500
