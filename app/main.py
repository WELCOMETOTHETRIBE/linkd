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
    """Initialize database on startup"""
    init_db()
    logging.info("Database initialized")
    logging.info(f"Application starting on port 8000")


if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)

