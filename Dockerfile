# Use Playwright's official Python image which includes all browser dependencies
FROM mcr.microsoft.com/playwright/python:v1.40.0-noble

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers (they should already be installed in the base image, but ensure they're there)
RUN playwright install chromium

# Copy application code
COPY . .

# Start the application (PORT is provided by Railway as environment variable)
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}

