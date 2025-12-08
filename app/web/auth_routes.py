"""Google OAuth authentication routes"""
import secrets
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from authlib.integrations.starlette_client import OAuth, OAuthError
from app.config import settings
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/web/templates")

# Initialize OAuth
oauth = OAuth()

def register_google_oauth():
    """Register Google OAuth - call this dynamically to handle environment variable changes"""
    if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
        try:
            # Check if already registered
            if hasattr(oauth, '_clients') and 'google' in oauth._clients:
                logger.info("Google OAuth already registered")
                return True
            
            oauth.register(
                name='google',
                client_id=settings.GOOGLE_CLIENT_ID,
                client_secret=settings.GOOGLE_CLIENT_SECRET,
                server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
                client_kwargs={
                    'scope': 'openid email profile'
                }
            )
            logger.info("Google OAuth registered successfully")
            logger.info(f"  Client ID: {settings.GOOGLE_CLIENT_ID[:30]}...")
            return True
        except Exception as e:
            logger.error(f"Failed to register Google OAuth: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    else:
        logger.warning(f"Google OAuth not configured - GOOGLE_CLIENT_ID: {bool(settings.GOOGLE_CLIENT_ID)}, GOOGLE_CLIENT_SECRET: {bool(settings.GOOGLE_CLIENT_SECRET)}")
        return False

# Try to register on module load
_google_oauth_registered = register_google_oauth()


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page"""
    # If already logged in, redirect to home
    if request.session.get("user"):
        return RedirectResponse(url="/", status_code=303)
    
    # Try to register OAuth dynamically (in case env vars were added after startup)
    register_google_oauth()
    
    error = request.query_params.get("error")
    google_enabled = bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)
    
    # Log for debugging
    logger.info(f"Login page - Google OAuth enabled: {google_enabled}")
    logger.info(f"  GOOGLE_CLIENT_ID set: {bool(settings.GOOGLE_CLIENT_ID)}")
    logger.info(f"  GOOGLE_CLIENT_SECRET set: {bool(settings.GOOGLE_CLIENT_SECRET)}")
    if settings.GOOGLE_CLIENT_ID:
        logger.info(f"  GOOGLE_CLIENT_ID preview: {settings.GOOGLE_CLIENT_ID[:20]}...")
    logger.info(f"  BASE_URL: {settings.BASE_URL}")
    
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": error,
        "google_enabled": google_enabled,
        "base_url": settings.BASE_URL
    })


@router.get("/auth/google/status")
async def google_auth_status():
    """Debug endpoint to check Google OAuth configuration"""
    # Try to register OAuth if credentials exist
    oauth_registered = register_google_oauth()
    
    # Check if OAuth client exists
    has_oauth_client = False
    try:
        if hasattr(oauth, '_clients') and 'google' in oauth._clients:
            has_oauth_client = True
        elif hasattr(oauth, 'google'):
            has_oauth_client = True
    except:
        pass
    
    return JSONResponse(content={
        "google_enabled": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
        "has_client_id": bool(settings.GOOGLE_CLIENT_ID),
        "has_client_secret": bool(settings.GOOGLE_CLIENT_SECRET),
        "client_id_preview": settings.GOOGLE_CLIENT_ID[:30] + "..." if settings.GOOGLE_CLIENT_ID and len(settings.GOOGLE_CLIENT_ID) > 30 else settings.GOOGLE_CLIENT_ID,
        "base_url": settings.BASE_URL,
        "oauth_registered": oauth_registered,
        "has_oauth_client": has_oauth_client,
        "redirect_uri": f"{settings.BASE_URL}/auth/google/callback"
    })


@router.get("/auth/google")
async def google_login(request: Request):
    """Initiate Google OAuth login"""
    # Try to register OAuth if not already registered (handles dynamic env var changes)
    if not register_google_oauth():
        logger.error("Google OAuth not configured - missing credentials")
        logger.error(f"  GOOGLE_CLIENT_ID: {bool(settings.GOOGLE_CLIENT_ID)}")
        logger.error(f"  GOOGLE_CLIENT_SECRET: {bool(settings.GOOGLE_CLIENT_SECRET)}")
        raise HTTPException(
            status_code=500,
            detail="Google OAuth not configured. Please set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in Railway environment variables."
        )
    
    # Construct redirect URI - use request base URL if available, otherwise use settings
    # This handles cases where the server is accessed via different URLs
    request_base_url = str(request.base_url).rstrip('/')
    if request_base_url.startswith('http://') or request_base_url.startswith('https://'):
        redirect_uri = f"{request_base_url}/auth/google/callback"
    else:
        redirect_uri = f"{settings.BASE_URL}/auth/google/callback"
    
    logger.info(f"Initiating Google OAuth")
    logger.info(f"  Request base URL: {request_base_url}")
    logger.info(f"  Settings BASE_URL: {settings.BASE_URL}")
    logger.info(f"  Using redirect_uri: {redirect_uri}")
    
    try:
        # Ensure OAuth is registered before using it
        if not hasattr(oauth, 'google') or 'google' not in oauth._clients:
            register_google_oauth()
        
        redirect_response = await oauth.google.authorize_redirect(request, redirect_uri)
        logger.info(f"OAuth redirect response created, redirecting to Google...")
        return redirect_response
    except AttributeError as e:
        logger.error(f"OAuth not registered: {e}")
        return RedirectResponse(
            url=f"/login?error=oauth_not_registered",
            status_code=303
        )
    except Exception as e:
        logger.error(f"Error initiating Google OAuth: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return RedirectResponse(
            url=f"/login?error=oauth_init_failed&details={str(e)[:100]}",
            status_code=303
        )


@router.get("/auth/google/callback")
async def google_callback(request: Request):
    """Handle Google OAuth callback"""
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as e:
        logger.error(f"OAuth error: {e}")
        error_msg = str(e)
        # Check if it's a redirect URI mismatch
        if "redirect_uri_mismatch" in error_msg.lower() or "redirect" in error_msg.lower():
            logger.error(f"Redirect URI mismatch. Expected: {settings.BASE_URL}/auth/google/callback")
            logger.error("Please ensure this exact URL is added to Google Cloud Console OAuth credentials")
        return RedirectResponse(
            url=f"/login?error=oauth_error&details={error_msg[:50]}",
            status_code=303
        )
    except Exception as e:
        logger.error(f"Error getting OAuth token: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return RedirectResponse(
            url=f"/login?error=token_error",
            status_code=303
        )
    
    # Get user info from Google
    try:
        user_info = token.get('userinfo')
        if not user_info:
            # Fetch user info if not in token
            resp = await oauth.google.get('https://www.googleapis.com/oauth2/v2/userinfo', token=token)
            user_info = resp.json()
        
        # Store user in session
        request.session["user"] = {
            "email": user_info.get("email"),
            "name": user_info.get("name"),
            "picture": user_info.get("picture"),
            "sub": user_info.get("sub"),  # Google user ID
        }
        
        logger.info(f"User logged in: {user_info.get('email')}")
        # Use absolute URL for redirect to ensure it works
        redirect_url = f"{settings.BASE_URL}/"
        return RedirectResponse(url=redirect_url, status_code=303)
        
    except Exception as e:
        logger.error(f"Error getting user info: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return RedirectResponse(
            url=f"/login?error=userinfo_error",
            status_code=303
        )


@router.get("/logout")
async def logout(request: Request):
    """Logout user"""
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)
