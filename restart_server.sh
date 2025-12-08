#!/bin/bash
# Kill any existing server on port 8000
echo "Killing existing server on port 8000..."
lsof -ti:8000 | xargs kill -9 2>/dev/null || echo "No process found on port 8000"

# Clear all LinkedIn sessions
echo "Clearing LinkedIn sessions..."
cd "$(dirname "$0")"
source venv/bin/activate
python clear_sessions.py

# Wait a moment
sleep 1

# Start the server
echo "Starting server..."
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

