#!/bin/bash
# Startup script for the Candidate Pool Scraper

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Run the application on port 8000
# Note: Port 5000 is often used by macOS AirPlay Receiver
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

