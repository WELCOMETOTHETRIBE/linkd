"""Phase 3: Scrape profile URLs using Quick PDF Scrape functionality"""
import json
import logging
from datetime import datetime
from app.browser import get_page
from app.auth import login
from app.url_scraper import scrape_url_to_pdf
from app.db.crud import (
    get_job, update_job, increment_processed_candidates, create_candidate_document
)
from app.config import settings

logger = logging.getLogger(__name__)


async def run_phase3_scrape_urls(job_id: int) -> None:
    """
    Phase 3: Scrape profile URLs using Quick PDF Scrape.
    This phase uses the same functionality as the /scrape-url endpoint.
    
    Steps:
    1. Load job from DB (must be phase2_completed)
    2. Parse profile URLs from JSON
    3. Launch browser & login to LinkedIn
    4. For each URL:
       - Use scrape_url_to_pdf to generate PDF
       - Parse and save candidate data
       - Wait delay between scrapes
    5. Mark as completed
    """
    job = get_job(job_id)
    if not job:
        logger.error(f"Job {job_id} not found")
        return
    
    if job.status != "completed":
        logger.error(f"Job {job_id} is not in completed status. Current status: {job.status}")
        update_job(
            job_id,
            status="failed",
            error_message=f"Cannot start scraping: job status is {job.status}, expected completed"
        )
        return
    
    if not job.profile_urls:
        logger.error(f"Job {job_id} has no profile URLs")
        update_job(
            job_id,
            status="failed",
            error_message="No profile URLs found"
        )
        return
    
    # Parse candidate summaries with URLs
    try:
        candidate_summaries = json.loads(job.profile_urls)
    except Exception as e:
        logger.error(f"Failed to parse profile URLs for job {job_id}: {e}")
        update_job(
            job_id,
            status="failed",
            error_message=f"Failed to parse profile URLs: {str(e)}"
        )
        return
    
    # Filter to only candidates with valid URLs
    valid_candidates = [
        s for s in candidate_summaries 
        if s.get("profile_url") and s.get("profile_url", "").startswith("http")
    ]
    
    total_candidates = len(valid_candidates)
    logger.info(f"Starting Phase 3 (scrape URLs) for job {job_id}: {total_candidates} URLs to scrape")
    
    # Mark job as scraping
    update_job(
        job_id,
        status="scraping",
        phase="scrape",
        processed_candidates=0,
        total_candidates=total_candidates
    )
    
    try:
        # Get stored LinkedIn cookies
        from app.db.linkedin_session import get_linkedin_session, _linkedin_sessions
        cookies = None
        
        if _linkedin_sessions:
            session_id = list(_linkedin_sessions.keys())[0]
            cookies = get_linkedin_session(session_id)
            logger.info(f"Retrieved {len(cookies) if cookies else 0} cookies from session_id: {session_id}")
        else:
            cookies = get_linkedin_session("default")
            logger.info(f"Retrieved {len(cookies) if cookies else 0} cookies from 'default' session")
        
        if not cookies:
            logger.warning("No LinkedIn cookies found. Will attempt login with credentials if available.")
        
        # Launch browser with cookies
        async with get_page(settings.BROWSER, headless=True, cookies=cookies) as page:
            page.set_default_timeout(60000)
            page.set_default_navigation_timeout(60000)
            
            # Try to login (will use cookies if available, otherwise credentials)
            await login(page, cookies=cookies)
            logger.info("Logged in to LinkedIn successfully")
            
            # Process each URL
            for idx, summary in enumerate(valid_candidates, 1):
                try:
                    profile_url = summary.get("profile_url")
                    candidate_name = summary.get("candidate_name", f"Candidate {idx}")
                    
                    if not profile_url:
                        logger.warning(f"Skipping candidate {idx}: no profile URL")
                        increment_processed_candidates(job_id)
                        continue
                    
                    logger.info(f"Scraping URL {idx}/{total_candidates}: {candidate_name} - {profile_url}")
                    
                    # Navigate to URL
                    try:
                        await page.goto(profile_url, wait_until="domcontentloaded", timeout=60000)
                        await page.wait_for_timeout(3000)
                    except Exception as e:
                        logger.error(f"Failed to navigate to {profile_url}: {e}")
                        increment_processed_candidates(job_id)
                        continue
                    
                    # Use Quick PDF Scrape functionality
                    result = await scrape_url_to_pdf(page, profile_url, require_login=False)
                    
                    if result["error"]:
                        logger.error(f"Error scraping {profile_url}: {result['error']}")
                        increment_processed_candidates(job_id)
                        continue
                    
                    # Create candidate document
                    candidate_data = {
                        "job_id": job_id,
                        "search_query": job.query,
                        "candidate_name": result["candidate_name"],
                        "profile_url": profile_url,
                        "role": summary.get("role"),
                        "location": summary.get("location"),
                        "pdf_path": result["pdf_path"],
                        "html_path": result["html_path"],
                        "json_path": result.get("json_path"),
                        "text_content": result["text_content"]
                    }
                    
                    # Add parsed PDF data if available
                    if result.get("parsed_pdf_data"):
                        parsed = result["parsed_pdf_data"]
                        if parsed.get("extracted_data"):
                            candidate_data["email"] = parsed["extracted_data"].get("email")
                            candidate_data["phone"] = parsed["extracted_data"].get("phone")
                    
                    create_candidate_document(candidate_data)
                    increment_processed_candidates(job_id)
                    logger.info(f"Processed URL {idx}/{total_candidates}: {candidate_name}")
                    
                    # Wait before next URL (respect rate limits)
                    if idx < total_candidates:
                        logger.info(f"Waiting {settings.SCRAPE_DELAY_SECONDS} seconds before next URL...")
                        await page.wait_for_timeout(settings.SCRAPE_DELAY_SECONDS * 1000)
                        
                except Exception as e:
                    logger.error(f"Error scraping URL {idx} in Phase 3 for job {job_id}: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
                    increment_processed_candidates(job_id)
                    continue
            
            # Mark job as scraped
            update_job(
                job_id,
                status="scraped",
                finished_at=datetime.utcnow()
            )
            logger.info(f"Scraping completed successfully for job {job_id}")
    
    except Exception as e:
        error_message = str(e)
        logger.error(f"Scraping failed for job {job_id}: {error_message}")
        update_job(
            job_id,
            status="failed",
            finished_at=datetime.utcnow(),
            error_message=f"Scraping error: {error_message}"
        )

