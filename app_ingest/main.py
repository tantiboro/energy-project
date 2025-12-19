import functions_framework
import os
import requests
from google.cloud import bigquery

# --- CONFIG ---
PROJECT_ID = os.environ.get("GCP_PROJECT_ID")
DATASET_ID = os.environ.get("DATASET_ID")
TABLE_ID = os.environ.get("TABLE_ID")
EIA_API_KEY = os.environ.get("EIA_API_KEY")

# Client
bq_client = bigquery.Client(project=PROJECT_ID)


def fetch_real_data():
    """Fetches the latest hour of PJM Load Data from EIA."""
    print("Querying EIA API...")

    url = "https://api.eia.gov/v2/electricity/rto/region-data/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "hourly",
        "data[0]": "value",
        "facets[respondent][]": "PJM",  # PJM Interconnection
        "facets[type][]": "D",  # D = Demand
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",  # Newest first
        "offset": 0,
        "length": 1,  # Just the latest hour
    }

    resp = requests.get(url, params=params)
    if resp.status_code != 200:
        raise Exception(f"EIA Error: {resp.text}")

    data = resp.json()
    if not data["response"]["data"]:
        print("No data returned from EIA.")
        return None

    # Parse result
    latest = data["response"]["data"][0]

    # EIA format: "2023-12-01T15" -> BigQuery standard: "2023-12-01T15:00:00"
    timestamp = latest["period"]
    if len(timestamp) == 13:  # Fix missing minutes if necessary
        timestamp += ":00:00"

    return {"timestamp": timestamp, "demand_mwh": float(latest["value"])}


@functions_framework.cloud_event
def main(cloud_event):
    try:
        row = fetch_real_data()
        if row:
            table_ref = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}"
            errors = bq_client.insert_rows_json(table_ref, [row])
            if errors:
                print(f"Insert Errors: {errors}")
            else:
                print(f"✅ Loaded: {row['timestamp']} - {row['demand_mwh']} MW")
        return "Done"
    except Exception as e:
        print(f"Error: {e}")
        raise e
