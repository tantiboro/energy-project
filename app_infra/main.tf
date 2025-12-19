provider "google" {
  project = "tanti-portfolio"
  region  = "us-central1"
}

# --- 1. ENABLE APIS FOR APP DEPLOYMENT ---
resource "google_project_service" "run_api" {
  service = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "artifact_api" {
  service = "artifactregistry.googleapis.com"
  disable_on_destroy = false
}

# --- 2. CREATE ARTIFACT REGISTRY (The Garage) ---
resource "google_artifact_registry_repository" "frontend_repo" {
  location      = "us-central1"
  repository_id = "energy-dashboard-repo"
  description   = "Docker repository for Streamlit App"
  format        = "DOCKER"
  depends_on    = [google_project_service.artifact_api]
}

# --- 3. LOOK UP EXISTING RESOURCES (From 'infra') ---
# We use 'data' blocks to find the resources you created in the other folder
data "google_bigquery_dataset" "existing_dataset" {
  dataset_id = "energy_data_prod"
}

data "google_storage_bucket" "existing_model_bucket" {
  # Replace with your ACTUAL bucket name found in infra/main.tf
  name = "tanti-portfolio-model-bucket" 
}

# --- 4. DEPLOY CLOUD RUN (The Server) ---
resource "google_cloud_run_service" "frontend_service" {
  name     = "energy-dashboard"
  location = "us-central1"
  depends_on = [google_project_service.run_api]

  template {
    spec {
      containers {
        # Point to the image we will build in the next step
        image = "us-central1-docker.pkg.dev/tanti-portfolio/energy-dashboard-repo/app:latest"
        
        # Connect the App to the Infrastructure via Env Vars
        env {
          name = "GCP_PROJECT_ID"
          value = "tanti-portfolio"
        }
        env {
          name = "DATASET_ID"
          value = data.google_bigquery_dataset.existing_dataset.dataset_id
        }
        env {
          name = "TABLE_ID"
          value = "hourly_load"
        }
        env {
          name = "MODEL_BUCKET"
          value = data.google_storage_bucket.existing_model_bucket.name
        }
      }
    }
  }

  traffic {
    percent         = 100
    latest_revision = true
  }
}

# --- 5. MAKE IT PUBLIC ---
resource "google_cloud_run_service_iam_member" "public_access" {
  service  = google_cloud_run_service.frontend_service.name
  location = google_cloud_run_service.frontend_service.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

output "dashboard_url" {
  value = google_cloud_run_service.frontend_service.status[0].url
}