"""Authentication for LinkedIn (candidate pool website)"""
from playwright.async_api import Page
from app.config import settings
import logging

logger = logging.getLogger(__name__)

# LinkedIn login selectors
LINKEDIN_EMAIL_SELECTOR = "input[name='session_key'], input[id='username'], input[type='email']"
LINKEDIN_PASSWORD_SELECTOR = "input[name='session_password'], input[id='password'], input[type='password']"
LINKEDIN_SUBMIT_SELECTOR = "button[type='submit'], button.sign-in-form__submit-button"
LINKEDIN_GOOGLE_BUTTON = "button[data-tracking-control-name='public_profile_nav-header-signin-alt'], button:has-text('Continue with Google'), a:has-text('Google')"
LINKEDIN_LOGGED_IN_INDICATOR = "nav.global-nav, [data-test-id='nav'], .global-nav__me"

# Google OAuth selectors (when LinkedIn redirects to Google)
GOOGLE_EMAIL_SELECTOR = "input[type='email'], input[id='identifierId']"
GOOGLE_NEXT_BUTTON = "button:has-text('Next'), #identifierNext"
GOOGLE_PASSWORD_SELECTOR = "input[type='password'], input[name='password']"
GOOGLE_PASSWORD_NEXT = "button:has-text('Next'), #passwordNext"


async def login(page: Page, cookies: list | None = None) -> None:
    """
    Log in to LinkedIn. Uses stored cookies if provided, otherwise uses email/password.
    
    Args:
        page: Playwright page object
        cookies: List of cookies to use (from stored LinkedIn session)
        
    Raises:
        Exception: If login fails or expected elements are not found
    """
    # Note: Cookies should already be in the browser context from get_page()
    # If cookies are provided here, they were likely already added, but we can verify
    if cookies:
        try:
            # Check if cookies are already in context
            existing_cookies = await page.context.cookies()
            if len(existing_cookies) == 0:
                # Only add if context is empty
                await page.context.add_cookies(cookies)
                logger.info(f"Added {len(cookies)} cookies to browser context in login()")
        except Exception as e:
            logger.warning(f"Failed to add cookies in login(): {e}")
    
    # Navigate to LinkedIn - always use the actual LinkedIn URL
    login_url = "https://www.linkedin.com/login"
    # If INTERNAL_SITE_BASE_URL is set and is a valid LinkedIn URL, use it
    if settings.INTERNAL_SITE_BASE_URL and settings.INTERNAL_SITE_BASE_URL.startswith("https://www.linkedin.com"):
        login_url = settings.INTERNAL_SITE_BASE_URL
    
    logger.info(f"Navigating to LinkedIn: {login_url}")
    try:
        await page.goto(login_url, wait_until="domcontentloaded", timeout=60000)
    except:
        # Fallback: try with load event
        try:
            await page.goto(login_url, wait_until="load", timeout=60000)
        except:
            # Last resort: navigate without strict waiting
            await page.goto(login_url, timeout=60000)
    await page.wait_for_timeout(3000)  # Wait for page to load
    
    # Check if already logged in (from cookies) - check URL first as it's faster
    current_url = page.url
    logger.info(f"Current URL after navigation: {current_url}")
    
    # Check URL for logged-in indicators
    logged_in_urls = ["linkedin.com/feed", "linkedin.com/in/", "linkedin.com/mynetwork", "linkedin.com/messaging"]
    if any(url_part in current_url for url_part in logged_in_urls):
        logger.info("Already logged in to LinkedIn (detected from URL)")
        return
    
    # Also check for logged-in UI elements
    try:
        await page.wait_for_selector(LINKEDIN_LOGGED_IN_INDICATOR, timeout=5000)
        logger.info("Already logged in to LinkedIn (detected from UI elements)")
        return
    except:
        pass  # Not logged in, continue with login flow
    
    # Check if we're on a login page
    if "linkedin.com/login" in current_url or "login" in current_url.lower():
        logger.info("On login page - cookies may not be working, will try credentials")
    else:
        logger.info(f"On unexpected page: {current_url} - will check if login is needed")
    
    # If cookies didn't work or weren't provided, try email/password (if available)
    if settings.INTERNAL_SITE_USERNAME and settings.INTERNAL_SITE_PASSWORD:
        logger.info("Using email/password login (cookies not available or expired)")
        await _login_with_email_password(page)
    else:
        raise Exception(
            "No LinkedIn session available. Please:\n"
            "1. Go to /linkedin/connect in the dashboard and connect via Google OAuth, OR\n"
            "2. Configure INTERNAL_SITE_USERNAME and INTERNAL_SITE_PASSWORD in .env"
        )
    
    # Wait for successful login
    try:
        await page.wait_for_selector(LINKEDIN_LOGGED_IN_INDICATOR, timeout=15000)
        logger.info("Successfully logged in to LinkedIn")
    except Exception as e:
        # Check URL to see if we're logged in
        current_url = page.url
        if "linkedin.com/feed" in current_url or "linkedin.com/in" in current_url:
            logger.info("Logged in (detected via URL)")
        else:
            logger.warning(f"Login verification failed: {e}")
            # Take a screenshot for debugging
            try:
                await page.screenshot(path="login_debug.png")
                logger.info("Screenshot saved to login_debug.png")
            except:
                pass
            raise Exception(f"Failed to verify LinkedIn login. Current URL: {current_url}")


async def _login_with_email_password(page: Page) -> None:
    """Login to LinkedIn using email and password"""
    logger.info("Attempting LinkedIn login with email/password")
    
    # Wait for login form
    try:
        await page.wait_for_selector(LINKEDIN_EMAIL_SELECTOR, timeout=10000)
    except Exception as e:
        # Try alternative selectors
        email_input = await page.query_selector("input[type='email'], input[name='session_key']")
        if not email_input:
            raise Exception(f"Could not find email input field: {e}")
    
    # Fill email
    await page.fill(LINKEDIN_EMAIL_SELECTOR, settings.INTERNAL_SITE_USERNAME)
    await page.wait_for_timeout(500)
    
    # Fill password
    await page.fill(LINKEDIN_PASSWORD_SELECTOR, settings.INTERNAL_SITE_PASSWORD)
    await page.wait_for_timeout(500)
    
    # Submit form
    await page.click(LINKEDIN_SUBMIT_SELECTOR)
    await page.wait_for_timeout(3000)  # Wait for navigation
    
    # Handle potential 2FA or verification
    current_url = page.url
    if "challenge" in current_url or "checkpoint" in current_url:
        logger.warning("LinkedIn is requesting additional verification (2FA/challenge)")
        logger.warning(f"Current URL: {current_url}")
        
        # Check if we can detect what type of challenge it is
        try:
            page_text = await page.evaluate("() => document.body.innerText")
            logger.info(f"Page content preview: {page_text[:500]}")
            
            # Check for common 2FA patterns
            if "verification code" in page_text.lower() or "enter code" in page_text.lower():
                logger.warning("LinkedIn is requesting a verification code (2FA)")
                raise Exception(
                    "LinkedIn requires two-factor authentication (2FA). "
                    "To use automated login, you have two options:\n"
                    "1. Temporarily disable 2FA on your LinkedIn account (not recommended for security)\n"
                    "2. Use LinkedIn's 'Remember this device' feature after logging in manually once\n"
                    "3. Export cookies from a browser session where you're already logged in"
                )
            elif "verify" in page_text.lower() or "security" in page_text.lower():
                logger.warning("LinkedIn is requesting security verification")
                raise Exception(
                    "LinkedIn is requesting additional security verification. "
                    "This may be due to:\n"
                    "- New login location/device\n"
                    "- Suspicious activity detection\n"
                    "- Account security settings\n\n"
                    "Please log in manually through a browser first, then export your session cookies."
                )
            else:
                raise Exception(
                    "LinkedIn is requesting additional verification. "
                    "Please check your LinkedIn account settings or log in manually first."
                )
        except Exception as e:
            # Re-raise if it's already our custom exception
            if "LinkedIn" in str(e):
                raise
            # Otherwise, provide generic error
            raise Exception(
                "LinkedIn requires additional verification (2FA/challenge). "
                "Automated login cannot bypass LinkedIn's security measures. "
                "Please log in manually through a browser and export your session cookies, "
                "or temporarily disable 2FA on your LinkedIn account."
            ) from e


async def _login_with_google(page: Page) -> None:
    """Login to LinkedIn using Google OAuth"""
    logger.info("Attempting LinkedIn login with Google OAuth")
    
    # Look for "Continue with Google" or similar button
    try:
        # Try multiple selectors for Google login button
        google_button = None
        selectors = [
            "button:has-text('Continue with Google')",
            "button:has-text('Sign in with Google')",
            "a:has-text('Google')",
            "[data-tracking-control-name*='google']",
            "button[aria-label*='Google']"
        ]
        
        for selector in selectors:
            try:
                google_button = await page.wait_for_selector(selector, timeout=2000)
                if google_button:
                    break
            except:
                continue
        
        if not google_button:
            # Fallback: look for any button/link containing "Google"
            all_buttons = await page.query_selector_all("button, a")
            for btn in all_buttons:
                text = await btn.inner_text()
                if "google" in text.lower():
                    google_button = btn
                    break
        
        if not google_button:
            logger.warning("Google login button not found, falling back to email/password")
            await _login_with_email_password(page)
            return
        
        # Click Google login button
        await google_button.click()
        await page.wait_for_timeout(3000)
        
        # Now handle Google OAuth flow
        current_url = page.url
        if "accounts.google.com" in current_url:
            logger.info("Redirected to Google OAuth")
            await _handle_google_oauth(page)
        else:
            # Might be a popup or iframe
            logger.info("Google OAuth might be in popup/iframe")
            await page.wait_for_timeout(3000)
            
    except Exception as e:
        logger.warning(f"Google OAuth failed: {e}, falling back to email/password")
        await _login_with_email_password(page)


async def _handle_google_oauth(page: Page) -> None:
    """Handle Google OAuth login flow"""
    logger.info("Handling Google OAuth login")
    
    # Wait for Google login page
    await page.wait_for_selector(GOOGLE_EMAIL_SELECTOR, timeout=10000)
    
    # Fill Google email (use LinkedIn username/email)
    await page.fill(GOOGLE_EMAIL_SELECTOR, settings.INTERNAL_SITE_USERNAME)
    await page.wait_for_timeout(500)
    
    # Click Next
    await page.click(GOOGLE_NEXT_BUTTON)
    await page.wait_for_timeout(2000)
    
    # Fill Google password (use LinkedIn password - assuming same Google account)
    try:
        await page.wait_for_selector(GOOGLE_PASSWORD_SELECTOR, timeout=5000)
        await page.fill(GOOGLE_PASSWORD_SELECTOR, settings.INTERNAL_SITE_PASSWORD)
        await page.wait_for_timeout(500)
        
        # Click Next/Submit
        await page.click(GOOGLE_PASSWORD_NEXT)
        await page.wait_for_timeout(3000)
        
        # Should be redirected back to LinkedIn
        logger.info("Google OAuth completed, waiting for LinkedIn redirect")
        await page.wait_for_timeout(3000)
        
    except Exception as e:
        logger.error(f"Error in Google OAuth password step: {e}")
        raise

