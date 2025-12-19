import os
import math
import random
import datetime
import pytz
from google.cloud import bigquery

# --- CONFIG ---
PROJECT_ID = "tanti-portfolio"  # Ensure this is correct
DATASET_ID = "energy_data_prod"
TABLE_ID = "hourly_load"


def generate_past_data(hours_back=720):
    """Generates 30 days of synthetic data."""
    print(f"Generating {hours_back} hours of synthetic history...")

    rows_to_insert = []
    tz = pytz.timezone("America/Chicago")
    end_time = datetime.datetime.now(tz)

    for i in range(hours_back):
        # Calculate time in the past
        current_time = end_time - datetime.timedelta(hours=i)

        # --- The Math (Same as your Cloud Function) ---
        hour_of_day = current_time.hour + (current_time.minute / 60)
        base_load = 10000
        peak_variation = 5000

        # Create the daily wave pattern
        daily_pattern = math.sin((hour_of_day - 6) * math.pi / 12)
        daily_factor = (daily_pattern + 1) / 2
        demand = base_load + (peak_variation * daily_factor)

        # Add random noise
        noise = random.uniform(-500, 500)
        final_demand = round(demand + noise, 2)

        rows_to_insert.append(
            {"timestamp": current_time.isoformat(), "demand_mwh": final_demand}
        )

    return rows_to_insert


def seed_database():
    # 1. Generate Data
    rows = generate_past_data()

    # 2. Connect to BigQuery
    client = bigquery.Client(project=PROJECT_ID)
    table_ref = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}"

    print(f"Inserting {len(rows)} rows into BigQuery...")

    # 3. Insert in batches (BigQuery likes chunks)
    batch_size = 500
    for i in range(0, len(rows), batch_size):
        batch = rows[i : i + batch_size]
        errors = client.insert_rows_json(table_ref, batch)
        if errors:
            print(f"❌ Error inserting batch {i}: {errors}")
        else:
            print(f"✅ Batch {i} inserted successfully.")


if __name__ == "__main__":
    seed_database()
