# Candidate Pool Scraper

A browser automation and scraping agent with a web dashboard for scraping candidate profiles from an internal candidate pool website.

## Features

- **LinkedIn Integration**: Authenticates to LinkedIn (email/password or Google OAuth) for scraping candidate profiles
- **Google OAuth Dashboard**: Secure dashboard login using Google OAuth
- **Direct URL Scraping**: Paste a LinkedIn profile URL and instantly generate a PDF
- **Browser Automation**: Uses Playwright (Chromium/Firefox) to navigate and scrape LinkedIn profiles
- **PDF Generation**: Automatically generates PDFs from candidate profile pages (Chromium print-to-PDF or HTML→PDF fallback)
- **Structured Data Extraction**: Parses HTML to extract candidate information (name, role, location, email, phone)
- **SQLite Database**: Stores all scraped data for searchability and export
- **Web Dashboard**: Browser-based interface to launch jobs, view progress, and browse candidates
- **Export Functionality**: Export filtered candidate results as CSV or JSON

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, SQLModel, Playwright
- **PDF Generation**: Playwright PDF (Chromium) or WeasyPrint (fallback)
- **HTML Parsing**: BeautifulSoup4
- **Frontend**: Jinja2 templates with Tailwind CSS (via CDN)

## Setup

### 1. Create Virtual Environment

```bash
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Install Playwright Browsers

```bash
playwright install chromium
# Or for Firefox:
# playwright install firefox
```

### 4. Configure Environment

Copy the example environment file and fill in your credentials:

```bash
cp settings.example.env .env
```

Edit `.env` and set:
- `INTERNAL_SITE_BASE_URL`: LinkedIn login URL (default: `https://www.linkedin.com/login`)
- `INTERNAL_SITE_USERNAME`: Your LinkedIn email (or Google email if using OAuth)
- `INTERNAL_SITE_PASSWORD`: Your LinkedIn password (or Google password if using OAuth)
- `LINKEDIN_USE_GOOGLE_OAUTH`: Set to `true` to use Google OAuth for LinkedIn login (default: `false`)
- `BROWSER`: `chromium` or `firefox` (default: `chromium`)

### 5. Configure Google OAuth (for Dashboard Login)

To enable Google login for the dashboard:

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the Google+ API
4. Go to **APIs & Services** > **Credentials**
5. Click **Create Credentials** > **OAuth client ID**
6. Choose **Web application**
7. Add authorized redirect URI: `http://localhost:8000/auth/google/callback`
8. Copy the **Client ID** and **Client Secret**
9. Add to your `.env` file:
   ```
   GOOGLE_CLIENT_ID=your_client_id_here
   GOOGLE_CLIENT_SECRET=your_client_secret_here
   SECRET_KEY=generate-a-random-secret-key-here
   BASE_URL=http://localhost:8000
   ```

**Note**: For production, update `BASE_URL` to your production domain and add the production callback URL in Google Cloud Console.

### 6. Run the Application

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Or use the built-in runner:

```bash
python -m app.main
```

Open your browser to `http://localhost:8000` - you'll be redirected to the login page if Google OAuth is configured.

**Note**: Port 5000 is often used by macOS AirPlay Receiver. If you need to use port 5000, you can:
1. Disable AirPlay Receiver in System Settings > General > AirDrop & Handoff
2. Or change the port in `app/main.py` and `run.sh` back to 5000

## Usage

### Quick URL Scraping

**Paste a URL and get a PDF instantly:**

1. Go to the home page
2. Paste a candidate profile URL in the "Quick PDF Scrape" form
3. Click "Generate PDF" - the PDF will download automatically

**Or use the API directly:**
```
GET /scrape-url?url=https://example.com/candidate/profile/123
```

**Get JSON info instead of PDF:**
```
GET /scrape-url?url=https://example.com/candidate/profile/123&return_pdf=false
```

### Web Dashboard

1. **Quick PDF Scrape**: Paste a URL on the home page for instant PDF generation
2. **Create a Scrape Job**: Enter a search query on the home page and click "Start Scrape Job"
3. **Monitor Progress**: View job status and progress on the Jobs page
4. **Browse Candidates**: Use the Candidates page to search and filter scraped profiles
5. **Export Data**: Export filtered results as CSV from the Candidates page

### CLI (Optional)

The CLI provides command-line access to the same functionality:

```bash
# Run a scrape job
python cli.py run-job "software engineer python"

# Search the database
python cli.py search-db --text "python" --role "engineer"

# Export to CSV
python cli.py export --text "python" --output candidates.csv
```

## Customization

### Updating Selectors

The application uses CSS selectors to interact with your internal website. You'll need to update these in the following files:

1. **Login Selectors** (`app/auth.py`):
   - `LOGIN_USERNAME_SELECTOR`
   - `LOGIN_PASSWORD_SELECTOR`
   - `LOGIN_SUBMIT_SELECTOR`
   - `DASHBOARD_SELECTOR`

2. **Search Selectors** (`app/search.py`):
   - `SEARCH_INPUT_SELECTOR`
   - `SEARCH_SUBMIT_SELECTOR`
   - `SEARCH_RESULTS_SELECTOR`
   - `CANDIDATE_NAME_SELECTOR`
   - `CANDIDATE_ROLE_SELECTOR`
   - `CANDIDATE_LOCATION_SELECTOR`
   - `CANDIDATE_LINK_SELECTOR`

3. **Profile Parsing** (`app/html_parser.py`):
   - Update the `name_selectors`, `role_selectors`, and `location_selectors` lists to match your site's HTML structure

### Database

The SQLite database is created automatically at `./candidate_pool.db`. You can inspect it using any SQLite client:

```bash
sqlite3 candidate_pool.db
```

## Project Structure

```
.
├── app/
│   ├── __init__.py
│   ├── config.py              # Configuration from .env
│   ├── browser.py             # Playwright browser management
│   ├── auth.py                # Login functionality
│   ├── search.py              # Candidate search
│   ├── scraper.py             # Profile scraping
│   ├── html_parser.py         # HTML parsing
│   ├── pdf_generator.py       # PDF generation
│   ├── workflow.py            # Job orchestration
│   ├── main.py                # FastAPI app entry point
│   ├── db/
│   │   ├── models.py          # SQLModel models
│   │   ├── session.py         # DB session management
│   │   └── crud.py            # Database operations
│   └── web/
│       ├── routes.py          # FastAPI routes
│       └── templates/         # Jinja2 templates
├── cli.py                     # Optional CLI
├── requirements.txt
├── settings.example.env
└── README.md
```

## Troubleshooting

### Playwright Browser Issues

If you encounter browser launch errors:

```bash
playwright install --force chromium
```

### PDF Generation Fails

If Chromium PDF generation fails, the system will automatically fall back to HTML→PDF using WeasyPrint. Ensure WeasyPrint is installed:

```bash
pip install weasyprint
```

### Selector Issues

If scraping fails, check the browser console and update selectors in the relevant files. You can run Playwright in non-headless mode for debugging by modifying `app/workflow.py`:

```python
async with get_page(settings.BROWSER, headless=False) as page:
```

## License

This project is for internal use only. Ensure you have authorization to automate the target website.

