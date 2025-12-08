"""Phase 2: Collect profile URLs only (no scraping)"""
import json
import logging
from datetime import datetime
from app.browser import get_page
from app.auth import login
from app.db.crud import (
    get_job, update_job
)
from app.config import settings

logger = logging.getLogger(__name__)


async def run_phase2_collect_urls(job_id: int) -> None:
    """
    Phase 2: Collect profile URLs by clicking through search results.
    This phase only collects URLs - no scraping happens here.
    
    Steps:
    1. Load job from DB (must be phase1_completed)
    2. Parse candidate summaries from Phase 1
    3. Launch browser & login to LinkedIn
    4. For each candidate:
       - Click on their row in search results
       - Extract the actual profile URL
       - Store URL in candidate summary
    5. Save updated URLs back to job.profile_urls
    6. Mark as phase2_completed
    """
    job = get_job(job_id)
    if not job:
        logger.error(f"Job {job_id} not found")
        return
    
    if job.status != "phase1_completed":
        logger.error(f"Job {job_id} is not in phase1_completed status. Current status: {job.status}")
        update_job(
            job_id,
            status="failed",
            error_message=f"Cannot start Phase 2: job status is {job.status}, expected phase1_completed"
        )
        return
    
    if not job.profile_urls:
        logger.error(f"Job {job_id} has no candidate summaries from Phase 1")
        update_job(
            job_id,
            status="failed",
            error_message="No candidate summaries found from Phase 1"
        )
        return
    
    # Parse candidate summaries (with indices)
    try:
        candidate_summaries = json.loads(job.profile_urls)
    except Exception as e:
        logger.error(f"Failed to parse candidate summaries for job {job_id}: {e}")
        update_job(
            job_id,
            status="failed",
            error_message=f"Failed to parse candidate summaries: {str(e)}"
        )
        return
    
    total_candidates = len(candidate_summaries)
    logger.info(f"Starting Phase 2 (collect URLs) for job {job_id}: {total_candidates} profiles to process")
    
    # Mark job as phase2_running
    update_job(
        job_id,
        status="phase2_running",
        phase="phase2",
        processed_candidates=0,
        total_candidates=total_candidates
    )
    
    try:
        # Get stored LinkedIn cookies - try to get from any available session
        from app.db.linkedin_session import get_linkedin_session, _linkedin_sessions
        cookies = None
        
        # Try to get cookies from any available session (in production, use proper session management)
        if _linkedin_sessions:
            # Get cookies from the first available session
            session_id = list(_linkedin_sessions.keys())[0]
            cookies = get_linkedin_session(session_id)
            logger.info(f"Retrieved {len(cookies) if cookies else 0} cookies from session_id: {session_id}")
        else:
            # Fallback to "default" if no sessions found
            cookies = get_linkedin_session("default")
            logger.info(f"Retrieved {len(cookies) if cookies else 0} cookies from 'default' session")
        
        if not cookies:
            logger.warning("No LinkedIn cookies found. Will attempt login with credentials if available.")
        
        # Launch browser with cookies
        async with get_page(settings.BROWSER, headless=True, cookies=cookies) as page:
            # Set longer timeout
            page.set_default_timeout(60000)
            page.set_default_navigation_timeout(60000)
            
            # Try to login (will use cookies if available, otherwise credentials)
            await login(page, cookies=cookies)
            logger.info("Logged in to LinkedIn successfully")
            
            # Navigate to search results page first
            import urllib.parse
            encoded_query = urllib.parse.quote(job.query)
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER"
            logger.info(f"Navigating to search results: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(5000)  # Wait for results to load
            
            # Import helper functions
            from app.search import get_result_row_locator, navigate_back_to_results, search_candidates
            
            # Re-find result rows dynamically each time (handles SPA re-renders)
            # Process each candidate by clicking their row to get the actual profile URL
            collected_urls = []
            for idx, summary in enumerate(candidate_summaries, 1):
                try:
                    row_index = summary.get("index", idx - 1)
                    candidate_name = summary.get("candidate_name", f"Candidate {idx}")
                    
                    logger.info(f"Collecting URL {idx}/{total_candidates}: {candidate_name} (row index {row_index})")
                    
                    # Verify we're on search results page, re-navigate if needed
                    current_url = page.url
                    if '/search/results/people/' not in current_url:
                        logger.info("Not on search results page, re-navigating...")
                        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
                        await page.wait_for_timeout(5000)
                    
                    # Re-find rows dynamically (SPA might have re-rendered)
                    logger.info(f"Re-finding result rows (current count may have changed)...")
                    
                    # Get the clickable row for this candidate (will find dynamically)
                    row = await get_result_row_locator(page, row_index)
                    
                    # Click the row and wait for profile to load
                    logger.info(f"Clicking row {row_index}...")
                    try:
                        # Wait for navigation or content change
                        async with page.expect_navigation(timeout=30000, wait_until="domcontentloaded"):
                            await row.click()
                    except:
                        # If no navigation, just click and wait
                        await row.click()
                        await page.wait_for_timeout(3000)
                    
                    # Wait for page to load
                    await page.wait_for_timeout(2000)
                    
                    # Get the profile URL after clicking (if navigation occurred)
                    profile_url = page.url
                    if '/in/' not in profile_url:
                        # Might be a modal - try to find URL in the page
                        try:
                            profile_link = page.locator('a[href*="/in/"]').first
                            profile_url = await profile_link.get_attribute("href")
                            if profile_url and not profile_url.startswith("http"):
                                profile_url = f"https://www.linkedin.com{profile_url}"
                        except:
                            profile_url = summary.get("profile_url")  # Fallback to original
                    
                    # Update summary with actual profile URL
                    summary["profile_url"] = profile_url
                    summary["collected"] = True
                    collected_urls.append(summary)
                    
                    logger.info(f"Collected URL {idx}/{total_candidates}: {profile_url}")
                    
                    # Update progress
                    update_job(
                        job_id,
                        processed_candidates=idx
                    )

                    # Navigate back to search results
                    await navigate_back_to_results(page)
                    
                    # Wait for results page to be ready
                    await page.wait_for_timeout(2000)
                    
                    # Verify we're back on search results page
                    current_url = page.url
                    if '/search/results/people/' not in current_url:
                        logger.warning(f"Not on search results page after navigation. URL: {current_url}")
                        # Re-navigate to search results
                        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
                        await page.wait_for_timeout(2000)

                    if idx < total_candidates:
                        logger.info(f"Waiting 2 seconds before next profile...")
                        await page.wait_for_timeout(2000)  # Short delay between URL collection
                except Exception as e:
                    logger.error(f"Error collecting URL {idx} (row {row_index}) in Phase 2 for job {job_id}: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
                    # Still add the summary even if URL collection failed
                    summary["collected"] = False
                    collected_urls.append(summary)
                    update_job(job_id, processed_candidates=idx)
                    # Try to get back to results page
                    try:
                        await navigate_back_to_results(page)
                    except:
                        pass
                    continue
            
            # Save collected URLs back to job
            update_job(
                job_id,
                status="phase2_completed",
                phase="phase2",
                profile_urls=json.dumps(collected_urls),
                finished_at=datetime.utcnow()
            )
            logger.info(f"Phase 2 completed successfully for job {job_id}. Collected {len(collected_urls)} URLs.")
    
    except Exception as e:
        error_message = str(e)
        logger.error(f"Phase 2 failed for job {job_id}: {error_message}")
        update_job(
            job_id,
            status="failed",
            finished_at=datetime.utcnow(),
            error_message=f"Phase 2 error: {error_message}"
        )

