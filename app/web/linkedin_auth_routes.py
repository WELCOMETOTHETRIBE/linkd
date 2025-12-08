"""LinkedIn authentication using credentials from environment variables"""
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
    """Page to connect LinkedIn using credentials"""
    # Ensure session_id exists
    if not request.session.get("session_id"):
        import secrets
        request.session["session_id"] = secrets.token_urlsafe(16)
    
    # Check if we're in a server environment
    is_server_env = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("DYNO") or os.getenv("PORT"))
    
    # Check if credentials are configured
    has_credentials = bool(settings.INTERNAL_SITE_USERNAME and settings.INTERNAL_SITE_PASSWORD)
    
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
        "is_server_env": is_server_env,
        "has_credentials": has_credentials
    })


@router.post("/linkedin/connect/start")
async def start_linkedin_connection(request: Request, background_tasks: BackgroundTasks):
    """
    Start LinkedIn connection process using credentials from environment variables.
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
    
    # Check if credentials are available
    has_username = bool(settings.INTERNAL_SITE_USERNAME)
    has_password = bool(settings.INTERNAL_SITE_PASSWORD)
    
    logger.info(f"Credential check - Username set: {has_username}, Password set: {has_password}")
    
    if not has_username or not has_password:
        error_msg = "LinkedIn credentials not configured. "
        if not has_username and not has_password:
            error_msg += "Please set both INTERNAL_SITE_USERNAME and INTERNAL_SITE_PASSWORD in Railway environment variables."
        elif not has_username:
            error_msg += "Please set INTERNAL_SITE_USERNAME in Railway environment variables."
        else:
            error_msg += "Please set INTERNAL_SITE_PASSWORD in Railway environment variables."
        
        logger.warning(f"LinkedIn connection attempt failed: {error_msg}")
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": error_msg
            }
        )
    
    async def authenticate_linkedin():
        """Run LinkedIn authentication using credentials"""
        try:
            logger.info("Starting LinkedIn authentication with credentials")
            
            # Use headless browser (works on Railway)
            async with get_page(settings.BROWSER, headless=True) as page:
                # Use the login function from app.auth
                from app.auth import login as linkedin_login
                await linkedin_login(page, cookies=None)
                
                # Wait a bit to ensure login is complete
                await page.wait_for_timeout(3000)
                
                # Verify we're logged in
                current_url = page.url
                logger.info(f"Current URL after login: {current_url}")
                
                # Check for various failure scenarios
                if "linkedin.com/login" in current_url:
                    # Still on login page - login may have failed
                    page_text = await page.evaluate("() => document.body.innerText")
                    if "incorrect" in page_text.lower() or "invalid" in page_text.lower():
                        return {
                            "success": False,
                            "error": "LinkedIn login failed - incorrect username or password"
                        }
                    elif "challenge" in current_url or "checkpoint" in current_url or "verification" in page_text.lower():
                        return {
                            "success": False,
                            "error": "LinkedIn requires two-factor authentication (2FA). Automated login cannot bypass 2FA. Please either:\n1. Temporarily disable 2FA on your LinkedIn account\n2. Log in manually and export your browser cookies\n3. Use LinkedIn's 'Remember this device' feature after logging in once"
                        }
                    else:
                        return {
                            "success": False,
                            "error": "LinkedIn login failed - please check credentials or account security settings"
                        }
                
                # Check for 2FA/challenge pages even if not on login page
                if "challenge" in current_url or "checkpoint" in current_url:
                    page_text = await page.evaluate("() => document.body.innerText")
                    return {
                        "success": False,
                        "error": "LinkedIn requires two-factor authentication (2FA). Automated login cannot bypass 2FA. Please either:\n1. Temporarily disable 2FA on your LinkedIn account\n2. Log in manually and export your browser cookies\n3. Use LinkedIn's 'Remember this device' feature after logging in once"
                    }
                
                # Get cookies from the authenticated session
                cookies = await page.context.cookies()
                logger.info(f"Retrieved {len(cookies)} cookies from authenticated session")
                
                # Store cookies
                from app.db.linkedin_session import save_linkedin_session
                save_linkedin_session(session_id, cookies)
                
                logger.info(f"LinkedIn authentication successful! Saved {len(cookies)} cookies")
                return {"success": True, "cookies_count": len(cookies), "session_id": session_id}
                    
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
                    "instructions": "Please check your LinkedIn credentials and try again"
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


@router.post("/linkedin/import-cookies")
async def import_linkedin_cookies(request: Request, cookies_json: str = Form(...)):
    """
    Import LinkedIn cookies from exported JSON.
    This allows users to export cookies from their browser and import them here.
    """
    try:
        import json
        
        # Ensure session_id exists
        if not request.session.get("session_id"):
            import secrets
            session_id = secrets.token_urlsafe(16)
            request.session["session_id"] = session_id
        else:
            session_id = request.session.get("session_id")
        
        # Parse the JSON cookies
        try:
            cookies = json.loads(cookies_json)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse cookies JSON: {e}")
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": f"Invalid JSON format: {str(e)}"
                }
            )
        
        # Ensure cookies is a list
        if not isinstance(cookies, list):
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Cookies must be a JSON array. Example: [{\"name\": \"li_at\", \"value\": \"...\", \"domain\": \".linkedin.com\"}]"
                }
            )
        
        # Validate and normalize cookies
        valid_cookies = []
        for cookie in cookies:
            if not isinstance(cookie, dict):
                continue
            
            # Ensure required fields
            if "name" not in cookie or "value" not in cookie:
                logger.warning(f"Skipping invalid cookie: missing name or value")
                continue
            
            # Set defaults for required Playwright fields
            if "domain" not in cookie:
                cookie["domain"] = ".linkedin.com"
            if "path" not in cookie:
                cookie["path"] = "/"
            
            # Ensure sameSite is valid if present
            if "sameSite" in cookie and cookie["sameSite"] not in ["Strict", "Lax", "None"]:
                cookie["sameSite"] = "Lax"
            
            valid_cookies.append(cookie)
        
        if not valid_cookies:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "No valid cookies found. Each cookie must have at least 'name' and 'value' fields."
                }
            )
        
        # Save to session storage
        from app.db.linkedin_session import save_linkedin_session
        save_linkedin_session(session_id, valid_cookies)
        
        # Also save to session
        request.session["linkedin_cookies"] = json.dumps(valid_cookies)
        request.session["linkedin_connected"] = True
        request.session["session_id"] = session_id
        
        logger.info(f"Imported {len(valid_cookies)} cookies for session_id: {session_id}")
        
        return JSONResponse(content={
            "success": True,
            "message": f"Successfully imported {len(valid_cookies)} cookies",
            "cookies_count": len(valid_cookies),
            "session_id": session_id
        })
        
    except Exception as e:
        logger.error(f"Error importing cookies: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": f"Failed to import cookies: {str(e)}"
            }
        )
