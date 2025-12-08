# Use Python 3.11 base image
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies required by Playwright
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers with system dependencies
RUN playwright install --with-deps chromium

# Copy application code
COPY . .

# Start the application (PORT is provided by Railway as environment variable)
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}

