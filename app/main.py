"""FastAPI application entry point"""
import logging
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from app.db.session import init_db
from app.web import routes
from app.web import linkedin_auth_routes
from app.web import auth_routes
from app.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Create FastAPI app
app = FastAPI(title="Candidate Pool Scraper", version="1.0.0")

# Add session middleware (required for OAuth)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    max_age=86400,  # 24 hours
    same_site="lax"
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/web/static"), name="static")

# Include routes
app.include_router(auth_routes.router)  # Google OAuth for dashboard login
app.include_router(routes.router)
app.include_router(linkedin_auth_routes.router)


@app.on_event("startup")
async def startup_event():
    """Initialize database and ensure Playwright browsers are installed"""
    init_db()
    logging.info("Database initialized")
    
    # Ensure Playwright browsers are installed (required for Railway)
    try:
        import subprocess
        import sys
        from pathlib import Path
        
        # Check if Chromium is installed
        playwright_cache = Path.home() / ".cache" / "ms-playwright"
        chromium_path = playwright_cache / "chromium-1091" / "chrome-linux" / "chrome"
        
        if not chromium_path.exists():
            logging.info("Playwright browsers not found. Installing Chromium...")
            # Install browser binaries
            install_result = subprocess.run(
                [sys.executable, "-m", "playwright", "install", "chromium"],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            if install_result.returncode == 0:
                logging.info("Playwright browsers installed successfully")
            else:
                logging.error(f"Failed to install Playwright browsers: {install_result.stderr}")
            
            # Install system dependencies
            logging.info("Installing Playwright system dependencies...")
            deps_result = subprocess.run(
                [sys.executable, "-m", "playwright", "install-deps", "chromium"],
                capture_output=True,
                text=True,
                timeout=300
            )
            if deps_result.returncode == 0:
                logging.info("Playwright system dependencies installed successfully")
            else:
                logging.warning(f"Failed to install Playwright system dependencies: {deps_result.stderr}")
                logging.warning("Browser operations may fail without system dependencies")
        else:
            logging.info("Playwright browsers already installed")
            # Still try to install deps in case they're missing
            logging.info("Checking Playwright system dependencies...")
            deps_result = subprocess.run(
                [sys.executable, "-m", "playwright", "install-deps", "chromium"],
                capture_output=True,
                text=True,
                timeout=300
            )
            if deps_result.returncode == 0:
                logging.info("Playwright system dependencies verified")
            else:
                logging.warning(f"System dependencies check failed: {deps_result.stderr}")
    except Exception as e:
        logging.warning(f"Could not verify/install Playwright browsers: {e}")
        logging.warning("The app will continue, but browser operations may fail")
    
    logging.info(f"Application starting on port 8000")


if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)

