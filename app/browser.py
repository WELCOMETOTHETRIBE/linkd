"""Playwright browser management"""
from contextlib import asynccontextmanager
from playwright.async_api import async_playwright, Page
from app.config import settings
import json
import logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def get_page(browser_name: str | None = None, headless: bool = True, cookies: list | None = None):
    """
    Context manager for Playwright browser page.
    
    Args:
        browser_name: "chromium" or "firefox" (defaults to settings.BROWSER)
        headless: Whether to run browser in headless mode
        cookies: List of cookies to set (from stored LinkedIn session)
                  Cookies should be in Playwright format: [{"name": "...", "value": "...", "domain": "...", "path": "..."}, ...]
    """
    browser_name = browser_name or settings.BROWSER
    async with async_playwright() as p:
        try:
            browser = await getattr(p, browser_name).launch(headless=headless)
        except Exception as e:
            error_msg = str(e)
            if "missing dependencies" in error_msg.lower() or "install-deps" in error_msg.lower():
                logger.error(f"Playwright browser launch failed due to missing system dependencies: {e}")
                logger.error("This usually happens on Railway. The build process should install dependencies automatically.")
                logger.error("If this persists, check Railway build logs to ensure 'playwright install-deps chromium' ran successfully.")
                raise Exception(
                    f"Playwright browser launch failed: Missing system dependencies. "
                    f"Please check Railway build logs. Error: {error_msg}"
                ) from e
            else:
                # Re-raise other errors as-is
                raise
        
        # Create context with proper settings for LinkedIn
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        # Add cookies if provided (for LinkedIn session reuse)
        # Cookies must be added BEFORE creating pages
        if cookies:
            try:
                # Ensure cookies have required fields
                valid_cookies = []
                for cookie in cookies:
                    if isinstance(cookie, dict):
                        # Ensure domain is set (required by Playwright)
                        if "domain" not in cookie or not cookie.get("domain"):
                            # Try to extract domain from cookie or use default
                            cookie["domain"] = cookie.get("domain", ".linkedin.com")
                        # Ensure path is set
                        if "path" not in cookie:
                            cookie["path"] = cookie.get("path", "/")
                        # Ensure sameSite is set if present
                        if "sameSite" in cookie and cookie["sameSite"] not in ["Strict", "Lax", "None"]:
                            cookie["sameSite"] = "Lax"
                        valid_cookies.append(cookie)
                
                if valid_cookies:
                    await context.add_cookies(valid_cookies)
                    logger.info(f"Added {len(valid_cookies)} cookies to browser context")
                else:
                    logger.warning("No valid cookies to add")
            except Exception as e:
                logger.error(f"Failed to add cookies to context: {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        page = await context.new_page()
        try:
            yield page
        finally:
            await context.close()
            await browser.close()

