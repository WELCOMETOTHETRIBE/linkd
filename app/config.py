"""Configuration settings from environment variables"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore"
    )
    
    INTERNAL_SITE_BASE_URL: str = "https://www.linkedin.com/login"  # LinkedIn login URL
    # LinkedIn credentials are optional - can use OAuth flow via dashboard instead
    INTERNAL_SITE_USERNAME: str | None = None  # LinkedIn email (optional - use OAuth flow in dashboard)
    INTERNAL_SITE_PASSWORD: str | None = None  # LinkedIn password (optional - use OAuth flow in dashboard)
    SCRAPE_DELAY_SECONDS: int = 20  # Delay between profile scrapes in phase 2
    BROWSER: str = "chromium"  # "chromium" or "firefox"
    DOWNLOAD_DIR: str = "./downloads"
    HTML_ARCHIVE_DIR: str = "./html_pages"
    DB_URL: str = "sqlite:///./candidate_pool.db"
    MAX_CONCURRENT_PROFILES: int = 2
    
    # Google OAuth Settings
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    SECRET_KEY: str = "change-this-secret-key-in-production"  # For session signing
    BASE_URL: str = "http://localhost:8000"  # Base URL for OAuth redirects (overridden by env var)


# Create singleton settings instance
# Note: LinkedIn credentials are optional - can use OAuth flow instead
try:
    settings = Settings()
    
    # Handle Railway's RAILWAY_PUBLIC_DOMAIN or custom BASE_URL
    railway_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN")
    custom_base_url = os.getenv("BASE_URL")
    
    if railway_domain:
        # Railway provides domain without protocol
        settings.BASE_URL = f"https://{railway_domain}" if not railway_domain.startswith("http") else railway_domain
    elif custom_base_url:
        settings.BASE_URL = custom_base_url
    
    # Log OAuth configuration status
    import logging
    logger = logging.getLogger(__name__)
    if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
        logger.info(f"✓ Google OAuth credentials detected - Client ID: {settings.GOOGLE_CLIENT_ID[:30]}...")
        logger.info(f"  BASE_URL: {settings.BASE_URL}")
    else:
        logger.info(f"⚠ Google OAuth not configured - GOOGLE_CLIENT_ID: {bool(settings.GOOGLE_CLIENT_ID)}, GOOGLE_CLIENT_SECRET: {bool(settings.GOOGLE_CLIENT_SECRET)}")
        if not settings.GOOGLE_CLIENT_ID:
            logger.info("  → Set GOOGLE_CLIENT_ID in Railway environment variables")
        if not settings.GOOGLE_CLIENT_SECRET:
            logger.info("  → Set GOOGLE_CLIENT_SECRET in Railway environment variables")
    
    # Ensure directories exist
    Path(settings.DOWNLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.HTML_ARCHIVE_DIR).mkdir(parents=True, exist_ok=True)
except Exception as e:
    import sys
    print(f"Error loading settings: {e}")
    print("Please create a .env file based on settings.example.env")
    print("Note: LinkedIn credentials (USERNAME/PASSWORD) are optional if using OAuth flow")
    sys.exit(1)

