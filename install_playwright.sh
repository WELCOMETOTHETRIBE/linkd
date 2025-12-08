#!/bin/bash
# Install Playwright browsers if they don't exist
# This script checks if Chromium is installed and installs it if missing

if [ ! -d "/root/.cache/ms-playwright/chromium-1091" ]; then
    echo "Playwright browsers not found. Installing Chromium..."
    playwright install chromium
    echo "Playwright browsers installed successfully."
else
    echo "Playwright browsers already installed."
fi

