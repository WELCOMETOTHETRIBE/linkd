"""LinkedIn Google OAuth authentication via embedded browser"""
import json
import logging
import asyncio
import os
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks, Query, Form
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from app.browser import get_page
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/web/templates")

# Store active connection processes (in production, use Redis or database)
_active_connections = {}


@router.get("/linkedin/connect")
async def linkedin_connect_page(request: Request):
    """Page to connect LinkedIn via Google OAuth"""
    # Ensure session_id exists
    if not request.session.get("session_id"):
        import secrets
        request.session["session_id"] = secrets.token_urlsafe(16)
    
    # Check if we're in a server environment
    is_server_env = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("DYNO") or os.getenv("PORT"))
    
    # Check session cookies first
    linkedin_connected = bool(request.session.get("linkedin_cookies"))
    
    # If not in session, check global storage with the session_id
    if not linkedin_connected:
        from app.db.linkedin_session import get_linkedin_session
        session_id = request.session.get("session_id")
        cookies = get_linkedin_session(session_id)
        if cookies:
            # Sync to session
            import json
            request.session["linkedin_cookies"] = json.dumps(cookies)
            request.session["linkedin_connected"] = True
            linkedin_connected = True
            logger.info(f"Restored LinkedIn session from storage for session_id: {session_id}")
    
    return templates.TemplateResponse("linkedin_connect.html", {
        "request": request,
        "linkedin_connected": linkedin_connected,
        "is_server_env": is_server_env
    })


@router.post("/linkedin/connect/start")
async def start_linkedin_connection(request: Request, background_tasks: BackgroundTasks):
    """
    Start LinkedIn connection process using Google OAuth.
    Opens a browser window for user to authenticate via Google.
    """
    # Generate or get session ID - MUST save to session immediately
    if not request.session.get("session_id"):
        import secrets
        session_id = secrets.token_urlsafe(16)
        request.session["session_id"] = session_id
        logger.info(f"Generated new session_id: {session_id}")
    else:
        session_id = request.session.get("session_id")
        logger.info(f"Using existing session_id: {session_id}")
    
    async def authenticate_linkedin():
        """Run LinkedIn authentication in background"""
        try:
            logger.info("Starting LinkedIn authentication with Google OAuth")
            
            # Check if we're in a server environment (Railway, Docker, etc.)
            # In these environments, we can't use non-headless mode
            is_server_env = os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("DYNO") or os.getenv("PORT")
            
            if is_server_env:
                # On Railway/server, we can't use interactive browser
                # Return an error explaining this limitation
                logger.warning("LinkedIn connection via browser not available on server environment")
                return {
                    "success": False,
                    "error": "LinkedIn browser-based authentication is not available on server environments. Please use email/password credentials or connect LinkedIn locally and export cookies."
                }
            
            # Open browser in non-headless mode so user can interact
            # Note: This requires the server to have display access (X11 on Linux, or run locally)
            async with get_page(settings.BROWSER, headless=False) as page:
                # Navigate to LinkedIn login
                await page.goto("https://www.linkedin.com/login", wait_until="networkidle")
                await page.wait_for_timeout(2000)
                
                logger.info("Looking for Google login button on LinkedIn")
                
                # Take a screenshot for debugging
                try:
                    await page.screenshot(path="linkedin_login_page.png")
                    logger.info("Screenshot saved to linkedin_login_page.png")
                except:
                    pass
                
                # Look for "Continue with Google" button - try multiple strategies
                google_button = None
                
                # Strategy 1: Common selectors
                selectors = [
                    "button:has-text('Continue with Google')",
                    "button:has-text('Sign in with Google')",
                    "button:has-text('Google')",
                    "a:has-text('Continue with Google')",
                    "a:has-text('Sign in with Google')",
                    "a:has-text('Google')",
                    "[data-tracking-control-name*='google']",
                    "[data-tracking-control-name*='Google']",
                    "button[aria-label*='Google']",
                    "button[aria-label*='google']",
                    ".google-sign-in",
                    "#google-signin",
                    "[href*='google']",
                    "[onclick*='google']"
                ]
                
                for selector in selectors:
                    try:
                        elements = await page.query_selector_all(selector)
                        if elements:
                            google_button = elements[0]
                            logger.info(f"Found Google button with selector: {selector}")
                            break
                    except:
                        continue
                
                # Strategy 2: Search all buttons/links for Google text
                if not google_button:
                    logger.info("Trying text-based search for Google button...")
                    all_buttons = await page.query_selector_all("button, a, div[role='button']")
                    for btn in all_buttons:
                        try:
                            text = await btn.inner_text()
                            if text and ("google" in text.lower() or "Continue with" in text):
                                # Check if it's actually a Google button
                                aria_label = await btn.get_attribute("aria-label") or ""
                                if "google" in text.lower() or "google" in aria_label.lower():
                                    google_button = btn
                                    logger.info(f"Found Google button by text: {text[:50]}")
                                    break
                        except:
                            continue
                
                # Strategy 3: Look for Google icon/image
                if not google_button:
                    logger.info("Trying to find Google button by image/icon...")
                    try:
                        google_icons = await page.query_selector_all("img[alt*='Google'], img[src*='google'], svg[aria-label*='Google']")
                        if google_icons:
                            # Find parent button/link
                            for icon in google_icons:
                                parent = await icon.evaluate_handle("el => el.closest('button, a, div[role=\"button\"]')")
                                if parent:
                                    google_button = parent
                                    logger.info("Found Google button via icon")
                                    break
                    except:
                        pass
                
                if google_button:
                    logger.info("Clicking Google login button...")
                    try:
                        await google_button.click()
                    except:
                        # Try JavaScript click as fallback
                        await google_button.evaluate("el => el.click()")
                    await page.wait_for_timeout(3000)
                    
                    # Wait for Google OAuth page or check if already redirected
                    logger.info("Waiting for Google OAuth page...")
                    current_url = page.url
                    
                    # Check if we're already on Google OAuth
                    if "accounts.google.com" in current_url:
                        logger.info("Already on Google OAuth page")
                    else:
                        # Wait for redirect to Google
                        try:
                            await page.wait_for_url("**/accounts.google.com/**", timeout=15000)
                            logger.info("Redirected to Google OAuth")
                        except:
                            # Maybe already redirected or button didn't work
                            current_url = page.url
                            logger.info(f"Current URL after click: {current_url}")
                            if "accounts.google.com" not in current_url:
                                # User might need to manually click - wait a bit and check again
                                await page.wait_for_timeout(5000)
                                current_url = page.url
                                if "accounts.google.com" not in current_url:
                                    logger.warning("Did not redirect to Google OAuth. User may need to click manually.")
                                    # Continue anyway - user can complete manually
                    
                    # Wait for user to complete Google OAuth and return to LinkedIn
                    logger.info("Waiting for user to complete Google OAuth and return to LinkedIn...")
                    logger.info("Please complete the Google OAuth flow in the browser window.")
                    
                    # Wait up to 5 minutes for return to LinkedIn
                    try:
                        await page.wait_for_url("**/linkedin.com/**", timeout=300000)  # 5 minutes
                    except:
                        # Check current URL - maybe already on LinkedIn
                        current_url = page.url
                        if "linkedin.com" in current_url:
                            logger.info(f"Already on LinkedIn: {current_url}")
                        else:
                            logger.warning(f"Timeout waiting for LinkedIn redirect. Current URL: {current_url}")
                    
                    # Wait a bit more for LinkedIn to fully load
                    await page.wait_for_timeout(5000)
                    
                    # Check if logged in - try multiple indicators
                    current_url = page.url
                    logger.info(f"Final URL check: {current_url}")
                    
                    # Check for logged-in indicators
                    logged_in = False
                    logged_in_urls = ["linkedin.com/feed", "linkedin.com/in", "linkedin.com/mynetwork", "linkedin.com/messaging"]
                    for url_part in logged_in_urls:
                        if url_part in current_url:
                            logged_in = True
                            break
                    
                    # Also check for logged-in UI elements
                    if not logged_in:
                        try:
                            await page.wait_for_selector("nav.global-nav, [data-test-id='nav'], .global-nav__me", timeout=3000)
                            logged_in = True
                        except:
                            pass
                    
                    if logged_in:
                        # Save cookies/session
                        cookies = await page.context.cookies()
                        cookies_json = json.dumps(cookies)
                        
                        # Store cookies
                        from app.db.linkedin_session import save_linkedin_session
                        save_linkedin_session(session_id, cookies)
                        
                        logger.info(f"LinkedIn authentication successful! Saved {len(cookies)} cookies")
                        return {"success": True, "cookies_count": len(cookies), "session_id": session_id}
                    else:
                        logger.warning(f"Authentication may have failed. Current URL: {current_url}")
                        # Still try to save cookies - might be logged in but URL is different
                        cookies = await page.context.cookies()
                        if cookies and len(cookies) > 5:  # LinkedIn usually has many cookies when logged in
                            from app.db.linkedin_session import save_linkedin_session
                            save_linkedin_session(session_id, cookies)
                            logger.info(f"Saved {len(cookies)} cookies even though URL check failed")
                            return {"success": True, "cookies_count": len(cookies), "session_id": session_id, "warning": "URL check inconclusive but cookies saved"}
                        return {"success": False, "error": f"Did not reach LinkedIn feed after OAuth. Current URL: {current_url}"}
                        
                else:
                    logger.warning("Google login button not found on LinkedIn page")
                    # Still try to wait - user might manually navigate
                    logger.info("Waiting 30 seconds for user to manually complete authentication...")
                    await page.wait_for_timeout(30000)
                    
                    # Check if user manually logged in
                    current_url = page.url
                    if "linkedin.com/feed" in current_url or "linkedin.com/in" in current_url or "linkedin.com/mynetwork" in current_url:
                        cookies = await page.context.cookies()
                        from app.db.linkedin_session import save_linkedin_session
                        save_linkedin_session(session_id, cookies)
                        logger.info(f"User manually logged in! Saved {len(cookies)} cookies")
                        return {"success": True, "cookies_count": len(cookies), "session_id": session_id}
                    
                    return {"success": False, "error": "Google login button not found. Please manually navigate to LinkedIn and sign in, then try again."}
                    
        except Exception as e:
            logger.error(f"LinkedIn authentication error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {"success": False, "error": str(e)}
    
    # Run authentication (this will block until complete or timeout)
    # In production, you might want to run this in a background task with WebSocket updates
    try:
        task_result = await authenticate_linkedin()
        
        if task_result.get("success"):
            # Save cookies to session
            from app.db.linkedin_session import get_linkedin_session
            cookies = get_linkedin_session(session_id)
            if cookies:
                import json
                request.session["linkedin_cookies"] = json.dumps(cookies)
                request.session["linkedin_connected"] = True
                request.session["session_id"] = session_id  # Ensure session ID is saved
                logger.info(f"Saved {len(cookies)} cookies to session for session_id: {session_id}")
            else:
                logger.warning(f"No cookies found in storage for session_id: {session_id}")
            
            return JSONResponse(content={
                "success": True,
                "message": "LinkedIn connected successfully!",
                "cookies_count": task_result.get("cookies_count", 0),
                "session_id": session_id
            })
        else:
            # Even if automatic detection failed, check if cookies were saved
            from app.db.linkedin_session import get_linkedin_session
            cookies = get_linkedin_session(session_id)
            if cookies and len(cookies) > 5:
                # Cookies were saved even though detection said it failed
                import json
                request.session["linkedin_cookies"] = json.dumps(cookies)
                request.session["linkedin_connected"] = True
                request.session["session_id"] = session_id  # Ensure session ID is saved
                logger.info(f"Recovered cookies from storage: {len(cookies)} cookies for session_id: {session_id}")
                return JSONResponse(content={
                    "success": True,
                    "message": "LinkedIn connection detected!",
                    "cookies_count": len(cookies),
                    "warning": "Automatic detection had issues but connection was successful"
                })
            
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": task_result.get("error", "Authentication failed"),
                    "instructions": "If you completed the OAuth flow, click 'Confirm Connection' button below"
                }
            )
    except Exception as e:
        logger.error(f"Error in authentication route: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": f"Server error: {str(e)}"
            }
        )


def _clear_linkedin_session(request: Request, clear_all: bool = False):
    """Helper function to clear LinkedIn session"""
    # Get session_id before clearing
    session_id = request.session.get("session_id")
    
    # Clear session cookies
    if "linkedin_connected" in request.session:
        request.session.pop("linkedin_connected", None)
    if "linkedin_cookies" in request.session:
        request.session.pop("linkedin_cookies", None)
    
    # Clear global storage
    if clear_all:
        # Clear all sessions
        from app.db.linkedin_session import clear_all_linkedin_sessions
        clear_all_linkedin_sessions()
        logger.info("Cleared all LinkedIn sessions")
    else:
        # Clear global storage for this session_id
        if session_id:
            from app.db.linkedin_session import clear_linkedin_session
            clear_linkedin_session(session_id)
            logger.info(f"Cleared LinkedIn session for session_id: {session_id}")
    
    # Regenerate session_id to ensure clean state
    import secrets
    new_session_id = secrets.token_urlsafe(16)
    request.session["session_id"] = new_session_id
    logger.info(f"Generated new session_id: {new_session_id}")


@router.get("/linkedin/disconnect")
async def disconnect_linkedin_get(request: Request, clear_all: bool = Query(False, description="Clear all sessions")):
    """
    Disconnect LinkedIn (GET endpoint - clear stored cookies from both session and global storage)
    
    Args:
        clear_all: If True, clears all sessions (not just current user's session)
    """
    try:
        _clear_linkedin_session(request, clear_all)
        logger.info("LinkedIn session disconnected successfully")
        return RedirectResponse(url="/linkedin/connect", status_code=303)
        
    except Exception as e:
        logger.error(f"Error disconnecting LinkedIn: {e}")
        import traceback
        logger.error(traceback.format_exc())
        # Still redirect even if there's an error
        return RedirectResponse(url="/linkedin/connect", status_code=303)


@router.post("/linkedin/disconnect")
async def disconnect_linkedin_post(request: Request, clear_all: str = Form("false")):
    """
    Disconnect LinkedIn (POST endpoint - clear stored cookies from both session and global storage)
    """
    try:
        clear_all_bool = clear_all.lower() == "true" if clear_all else False
        _clear_linkedin_session(request, clear_all_bool)
        logger.info(f"LinkedIn session disconnected successfully (clear_all={clear_all_bool})")
        return RedirectResponse(url="/linkedin/connect", status_code=303)
        
    except Exception as e:
        logger.error(f"Error disconnecting LinkedIn: {e}")
        import traceback
        logger.error(traceback.format_exc())
        # Still redirect even if there's an error
        return RedirectResponse(url="/linkedin/connect", status_code=303)


@router.get("/linkedin/status")
async def linkedin_status(request: Request):
    """Check LinkedIn connection status"""
    # Ensure session_id exists
    if not request.session.get("session_id"):
        import secrets
        request.session["session_id"] = secrets.token_urlsafe(16)
    
    # Check session first
    has_cookies = bool(request.session.get("linkedin_cookies"))
    
    # Also check global storage with the actual session_id
    if not has_cookies:
        from app.db.linkedin_session import get_linkedin_session
        session_id = request.session.get("session_id")
        logger.info(f"Checking status for session_id: {session_id}")
        cookies = get_linkedin_session(session_id)
        if cookies:
            # Sync to session
            import json
            request.session["linkedin_cookies"] = json.dumps(cookies)
            request.session["linkedin_connected"] = True
            has_cookies = True
            logger.info(f"Restored {len(cookies)} cookies from storage for session_id: {session_id}")
    
    return JSONResponse(content={
        "connected": has_cookies,
        "has_cookies": has_cookies,
        "session_id": request.session.get("session_id")
    })


@router.post("/linkedin/connect/confirm")
async def confirm_linkedin_connection(request: Request):
    """
    Manually confirm LinkedIn connection after user completes OAuth.
    This endpoint checks if cookies are available and saves them to session.
    """
    # Ensure session_id exists
    if not request.session.get("session_id"):
        import secrets
        request.session["session_id"] = secrets.token_urlsafe(16)
    
    from app.db.linkedin_session import get_linkedin_session
    session_id = request.session.get("session_id")
    logger.info(f"Confirming connection for session_id: {session_id}")
    
    cookies = get_linkedin_session(session_id)
    
    if cookies:
        import json
        request.session["linkedin_cookies"] = json.dumps(cookies)
        request.session["linkedin_connected"] = True
        request.session["session_id"] = session_id  # Ensure it's saved
        logger.info(f"Confirmed connection: {len(cookies)} cookies saved to session")
        return JSONResponse(content={
            "success": True,
            "message": "LinkedIn connection confirmed",
            "cookies_count": len(cookies),
            "session_id": session_id
        })
    else:
        logger.warning(f"No cookies found for session_id: {session_id}")
        # Try to list all available sessions for debugging
        from app.db.linkedin_session import _linkedin_sessions
        available_sessions = list(_linkedin_sessions.keys())
        logger.info(f"Available sessions: {available_sessions}")
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": f"No LinkedIn session found for session_id: {session_id}. Please complete the authentication flow first.",
                "available_sessions": available_sessions[:5]  # Show first 5 for debugging
            }
        )
