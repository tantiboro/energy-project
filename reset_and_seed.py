import os
import requests
from google.cloud import bigquery

# --- CONFIG ---
PROJECT_ID = "tanti-portfolio"
DATASET_ID = "energy_data_prod"
TABLE_ID = "hourly_load"
# Paste your API key here for this one-off script
EIA_API_KEY = "0G4egnhb6PMwehak3obWiRQkcDExkgpIQ2JG8GOr"


def reset_and_seed():
    client = bigquery.Client(project=PROJECT_ID)
    table_ref = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}"

    # 1. TRUNCATE (Wipe) the table
    print("⚠️  Wiping old synthetic data...")
    query = f"TRUNCATE TABLE `{table_ref}`"
    client.query(query).result()
    print("Table is clean.")

    # 2. Fetch 30 Days (720 hours) of REAL data
    print("Fetching 720 hours of PJM history...")
    url = "https://api.eia.gov/v2/electricity/rto/region-data/data/"
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "hourly",
        "data[0]": "value",
        "facets[respondent][]": "PJM",
        "facets[type][]": "D",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "offset": 0,
        "length": 720,
    }

    resp = requests.get(url, params=params)
    data = resp.json()["response"]["data"]

    rows_to_insert = []
    for item in data:
        ts = item["period"]
        if len(ts) == 13:
            ts += ":00:00"

        rows_to_insert.append({"timestamp": ts, "demand_mwh": float(item["value"])})

    # 3. Insert
    print(f"Inserting {len(rows_to_insert)} real rows...")
    errors = client.insert_rows_json(table_ref, rows_to_insert)

    if not errors:
        print("✅ Success! You are now running on REAL DATA.")
    else:
        print("Errors:", errors)


if __name__ == "__main__":
    reset_and_seed()
