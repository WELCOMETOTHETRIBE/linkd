"""High-level workflow orchestration for scrape jobs"""
import logging
from datetime import datetime
from app.browser import get_page
from app.auth import login
from app.search import search_candidates
from app.scraper import process_candidate_profile
from app.db.crud import (
    get_job, update_job, increment_processed_candidates, create_candidate_document
)
from app.config import settings

logger = logging.getLogger(__name__)


async def run_scrape_job(job_id: int) -> None:
    """
    Orchestrate one full scrape job.
    
    Steps:
    1. Load job from DB and mark as running
    2. Launch browser & login
    3. Search candidates
    4. For each candidate: process profile, save to DB, update progress
    5. Update job status on completion/failure
    """
    job = get_job(job_id)
    if not job:
        logger.error(f"Job {job_id} not found")
        return
    
    # Mark job as running
    update_job(job_id, status="running", started_at=datetime.utcnow())
    logger.info(f"Starting job {job_id} with query: {job.query}")
    
    try:
        # Launch browser and login
        async with get_page(settings.BROWSER, headless=True) as page:
            await login(page)
            logger.info("Logged in successfully")
            
            # Search for candidates
            summaries = await search_candidates(page, job.query, max_results=None)
            total_candidates = len(summaries)
            
            # Update job with total count
            update_job(job_id, total_candidates=total_candidates)
            logger.info(f"Found {total_candidates} candidates")
            
            # Process each candidate
            for idx, summary in enumerate(summaries, 1):
                try:
                    logger.info(f"Processing candidate {idx}/{total_candidates}: {summary.get('candidate_name', 'Unknown')}")
                    
                    # Process the profile
                    candidate_data = await process_candidate_profile(
                        page, summary, job, use_print_pdf=True
                    )
                    
                    # Add job-related fields
                    candidate_data["job_id"] = job_id
                    candidate_data["search_query"] = job.query
                    
                    # Insert into database
                    create_candidate_document(candidate_data)
                    
                    # Increment progress
                    increment_processed_candidates(job_id)
                    
                except Exception as e:
                    logger.error(f"Error processing candidate {summary.get('profile_url', 'unknown')}: {e}")
                    # Continue with next candidate
                    increment_processed_candidates(job_id)
                    continue
            
            # Mark job as completed
            update_job(
                job_id,
                status="completed",
                finished_at=datetime.utcnow()
            )
            logger.info(f"Job {job_id} completed successfully")
    
    except Exception as e:
        error_message = str(e)
        logger.error(f"Job {job_id} failed: {error_message}")
        update_job(
            job_id,
            status="failed",
            finished_at=datetime.utcnow(),
            error_message=error_message
        )

