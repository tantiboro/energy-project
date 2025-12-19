# ⚡ Serverless Energy Forecasting Platform

A full-stack, automated machine learning pipeline that forecasts real-time energy demand for the PJM electricity grid. 

**Live Demo:** [https://energy-dashboard-tizggu24eq-uc.a.run.app](https://energy-dashboard-tizggu24eq-uc.a.run.app)

## 🏗 Architecture
This project uses a **Serverless** architecture on Google Cloud Platform, fully managed by **Terraform**.

* **Infrastructure as Code:** Terraform (Split into `infra` for stateful resources and `app_infra` for stateless deployment).
* **Ingestion:** Python Cloud Functions fetch hourly load data from the **EIA Government API**.
* **Storage:** Google BigQuery (Data Warehouse) and Cloud Storage (Model Artifacts).
* **ML Pipeline:** An automated "Model Tournament" trains multiple algorithms (Linear Regression, Random Forest, Gradient Boosting), selects the best performer based on MAE, and promotes it to production.
* **Frontend:** Streamlit dashboard containerized with **Docker** and hosted on **Cloud Run**.

## 🚀 Key Features
* **Self-Healing:** The pipeline retrains weekly to adapt to changing seasonal patterns.
* **Cost-Efficient:** Uses serverless components that scale to zero (Costs <$1/month).
* **Secure:** API keys and configuration managed via Terraform variables and environment injection.

## 🛠 Tech Stack
* **Cloud:** Google Cloud Platform (GCP)
* **IaC:** Terraform
* **Language:** Python 3.10
* **Libraries:** Scikit-Learn, Pandas, Plotly, Streamlit
* **DevOps:** Docker, Artifact Registry

## 📂 Project Structure
```text
├── infra/              # Terraform for Database, Storage, & Functions
├── app_infra/          # Terraform for Cloud Run & Docker Registry
├── app_ingest/         # Python code for Data Collection (ETL)
├── app_train/          # Python code for ML Training (AutoML)


🏃‍♂️ How to Run Locally
Clone the repo

Set up GCP Credentials (gcloud auth application-default login)

Run the dashboard:

# Bash

cd app_frontend
pip install -r requirements.txt
streamlit run main.py

### **Step 3: Push to GitHub (Safely)**
Since we just fixed the API key issue, you are safe to push.

1.  **Initialize Git:**
    ```bash
    cd ~/energy-project
    git init
    ```

2.  **Double Check Ignored Files:**
    Run this to ensure your secrets are **NOT** being tracked.
    ```bash
    git status
    ```
    * **STOP** if you see `terraform.tfvars`, `.env`, or `.tfstate`.
    * **PROCEED** if you only see python files, `main.tf`, `variables.tf`, and `Dockerfile`.

3.  **Commit and Push:**
    ```bash
    git add .
    git commit -m "Initial release of Energy Forecasting Platform"
    
    # Create a repo on GitHub.com and copy the link
    git branch -M main
    git remote add origin https://github.com/YOUR_USERNAME/energy-forecasting.git
    git push -u origin main
    ```