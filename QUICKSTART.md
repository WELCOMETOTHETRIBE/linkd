# Quick Start Guide

## 1. Install Dependencies

```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python packages
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

## 2. Configure Environment

```bash
# Copy example env file
cp settings.example.env .env

# Edit .env and add your credentials
# Required:
# - INTERNAL_SITE_BASE_URL
# - INTERNAL_SITE_USERNAME  
# - INTERNAL_SITE_PASSWORD
```

## 3. Update Selectors

Before running, you need to update the CSS selectors to match your internal website:

1. **Login selectors** (`app/auth.py`):
   - Update `LOGIN_USERNAME_SELECTOR`
   - Update `LOGIN_PASSWORD_SELECTOR`
   - Update `LOGIN_SUBMIT_SELECTOR`
   - Update `DASHBOARD_SELECTOR` (element that appears after login)

2. **Search selectors** (`app/search.py`):
   - Update `SEARCH_INPUT_SELECTOR`
   - Update `SEARCH_SUBMIT_SELECTOR`
   - Update `SEARCH_RESULTS_SELECTOR`
   - Update candidate field selectors (name, role, location, link)

3. **Profile parsing** (`app/html_parser.py`):
   - Update selector lists for name, role, location extraction

## 4. Run the Application

```bash
# Option 1: Use the startup script
./run.sh

# Option 2: Direct uvicorn command
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Option 3: Python module
python -m app.main
```

The dashboard will be available at: **http://localhost:8000**

**Note**: Port 5000 is often used by macOS AirPlay Receiver. The app uses port 8000 by default to avoid conflicts.

## 5. First Scrape Job

1. Open http://localhost:8000 in your browser
2. Enter a search query (e.g., "software engineer python")
3. Click "Start Scrape Job"
4. Monitor progress on the Jobs page
5. View scraped candidates on the Candidates page

## Troubleshooting

- **Browser launch errors**: Run `playwright install --force chromium`
- **Selector errors**: Run Playwright in non-headless mode (edit `app/workflow.py`, set `headless=False`) to see what's happening
- **PDF generation fails**: WeasyPrint will be used as fallback automatically
- **Database errors**: Delete `candidate_pool.db` to reset

