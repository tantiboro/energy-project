# 1. Use an official lightweight Python image
FROM python:3.10-slim

# 2. Set the working directory inside the container
WORKDIR /app

# 3. Copy requirements first (to cache dependencies)
COPY requirements.txt .

# 4. Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the rest of the app code
COPY . .

# 6. Expose the port Streamlit uses
EXPOSE 8080

# 7. Run the app
# Streamlit typically runs on port 8501, but Cloud Run expects 8080.
# We configure Streamlit to listen on 8080.
CMD ["streamlit", "run", "main.py", "--server.port=8080", "--server.address=0.0.0.0"]