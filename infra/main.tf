# main.tf

provider "google" {
  project = "tanti-portfolio" # REPLACE THIS
  region  = "us-central1"
}

# --- ENABLE GOOGLE CLOUD APIS ---

resource "google_project_service" "scheduler_api" {
  project = "tanti-portfolio" # Ensure this matches your project ID
  service = "cloudscheduler.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "functions_api" {
  project = "tanti-portfolio"
  service = "cloudfunctions.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "build_api" {
  project = "tanti-portfolio"
  service = "cloudbuild.googleapis.com"
  disable_on_destroy = false
}

# 1. BigQuery Dataset (The Data Warehouse)
resource "google_bigquery_dataset" "energy_dataset" {
  dataset_id                  = "energy_data_prod"
  friendly_name               = "Energy Consumption Data"
  description                 = "Hourly energy consumption data fetched from external API"
  location                    = "US"
}

# --- BIGQUERY TABLE SCHEMA ---

resource "google_bigquery_table" "energy_table" {
  dataset_id = google_bigquery_dataset.energy_dataset.dataset_id
  table_id   = "hourly_load"
  project    = "tanti-portfolio" # Ensure this matches

  # This deletes the data if you run 'terraform destroy'. 
  # Set to false for production to prevent accidental data loss.
  deletion_protection = false 

  schema = <<EOF
[
  {
    "name": "timestamp",
    "type": "TIMESTAMP",
    "mode": "REQUIRED",
    "description": "The time of the energy reading"
  },
  {
    "name": "demand_mwh",
    "type": "FLOAT",
    "mode": "REQUIRED",
    "description": "Total energy demand in Megawatt Hours"
  }
]
EOF
}

# 2. Storage Bucket (To store your Python code)
resource "google_storage_bucket" "function_bucket" {
  name     = "tanti-portfolio-code-bucket" # REPLACE THIS (Must be globally unique)
  location = "US"
}

# 3. Zip and Upload the Python Code (Automates deployment)
data "archive_file" "source_zip" {
  type        = "zip"
  source_dir  = "../app_ingest" # <--- FIXED: Matches your actual folder
  output_path = "/tmp/function.zip"
}

resource "google_storage_bucket_object" "zip_object" {
  name   = "source.zip"
  bucket = google_storage_bucket.function_bucket.name
  source = data.archive_file.source_zip.output_path
}

# 4. Pub/Sub Topic ( The Trigger Mechanism)
resource "google_pubsub_topic" "trigger_topic" {
  name = "energy-fetch-trigger"
}

# 5. Cloud Scheduler (The "Alarm Clock")
resource "google_cloud_scheduler_job" "hourly_job" {
  name        = "hourly-energy-fetch"
  description = "Triggers the Cloud Function every hour"
  schedule    = "0 * * * *" # Cron syntax for "Every hour on the hour"
  time_zone   = "America/Chicago"

  pubsub_target {
    topic_name = google_pubsub_topic.trigger_topic.id
    data       = base64encode("trigger")
  }
}

# 6. Cloud Function (The Worker)
resource "google_cloudfunctions_function" "energy_function" {
  name        = "fetch-energy-data"
  description = "Fetches energy data and loads to BigQuery"
  runtime     = "python310"

  available_memory_mb   = 256
  source_archive_bucket = google_storage_bucket.function_bucket.name
  source_archive_object = google_storage_bucket_object.zip_object.name
  entry_point           = "main" # The function name in your python file

  event_trigger {
    event_type = "google.pubsub.topic.publish"
    resource   = google_pubsub_topic.trigger_topic.name
  }

  environment_variables = {
    DATASET_ID = google_bigquery_dataset.energy_dataset.dataset_id
    TABLE_ID   = "hourly_load"# REPLACE THIS with your actual key inside the quotes
    EIA_API_KEY = var.eia_api_key
  }
  # ADD THIS BLOCK:
  depends_on = [
    google_project_service.functions_api,
    google_project_service.build_api
  ]
}

# 1. Bucket to store the Trained Model
resource "google_storage_bucket" "model_bucket" {
  name     = "tanti-portfolio-model-bucket" # REPLACE THIS
  location = "US"
}

# 2. Zip the Training Code
data "archive_file" "train_zip" {
  type        = "zip"
  source_dir  = "../app_train"
  output_path = "/tmp/train_function.zip"
}

resource "google_storage_bucket_object" "train_zip_object" {
  name   = "train_source.zip"
  bucket = google_storage_bucket.function_bucket.name # Reusing the code bucket from Phase 1
  source = data.archive_file.train_zip.output_path
}

## 3. Cloud Function for Training (Standard / Lightweight)
resource "google_cloudfunctions_function" "train_function" {
  name        = "train-energy-model"
  description = "Retrains a Scikit-Learn model using BigQuery data"
  runtime     = "python310"

  available_memory_mb   = 512  # Much cheaper than 2048 MB
  timeout               = 60   # Standard timeout

  source_archive_bucket = google_storage_bucket.function_bucket.name
  source_archive_object = google_storage_bucket_object.train_zip_object.name
  entry_point           = "train_model_entry_point"

  trigger_http          = true 

  environment_variables = {
    GCP_PROJECT_ID = "tanti-portfolio" # REPLACE THIS
    TABLE_ID       = "${google_bigquery_dataset.energy_dataset.project}.${google_bigquery_dataset.energy_dataset.dataset_id}.hourly_load"
    MODEL_BUCKET   = google_storage_bucket.model_bucket.name
  }

  # ADD THIS BLOCK:
  depends_on = [
    google_project_service.functions_api,
    google_project_service.build_api
  ]

}

# 4. (Optional) Weekly Scheduler for Retraining
# You don't need to retrain every hour. Once a week is usually enough.
resource "google_cloud_scheduler_job" "weekly_retrain" {
  name        = "weekly-model-retrain"
  description = "Triggers the training function every Sunday at midnight"
  schedule    = "0 0 * * 0" 
  time_zone   = "America/Chicago"

  http_target {
    http_method = "GET"
    uri         = google_cloudfunctions_function.train_function.https_trigger_url
    
    # Simple auth setup for the scheduler to call the function
    oidc_token {
      service_account_email = google_service_account.scheduler_invoker.email
      audience = google_cloudfunctions_function.train_function.https_trigger_url
    }
  }
}

# Service account for the scheduler (Standard security practice)
resource "google_service_account" "scheduler_invoker" {
  account_id   = "scheduler-invoker"
  display_name = "Cloud Scheduler Invoker"
}

resource "google_cloudfunctions_function_iam_member" "invoker" {
  project        = google_cloudfunctions_function.train_function.project
  region         = google_cloudfunctions_function.train_function.region
  cloud_function = google_cloudfunctions_function.train_function.name

  role   = "roles/cloudfunctions.invoker"
  member = "serviceAccount:${google_service_account.scheduler_invoker.email}"
}