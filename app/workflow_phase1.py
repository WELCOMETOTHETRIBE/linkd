"""Search LinkedIn and automatically collect profile URLs"""
import json
import logging
from datetime import datetime
from app.browser import get_page
from app.auth import login
from app.search import search_candidates, get_result_row_locator, navigate_back_to_results
from app.db.crud import get_job, update_job
from app.config import settings

logger = logging.getLogger(__name__)


async def run_search_and_collect_urls(job_id: int) -> None:
    """
    Search LinkedIn and automatically collect profile URLs in one step.
    
    Steps:
    1. Load job from DB and mark as running
    2. Launch browser & login to LinkedIn
    3. Search for candidates
    4. Click through each result to get actual profile URLs
    5. Store URLs in job.profile_urls (JSON array)
    6. Mark as completed
    """
    job = get_job(job_id)
    if not job:
        logger.error(f"Job {job_id} not found")
        return
    
    # Mark job as running
    update_job(
        job_id,
        status="running",
        phase="search",
        started_at=datetime.utcnow(),
        processed_candidates=0
    )
    logger.info(f"Starting search and URL collection for job {job_id} with query: {job.query}")
    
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
            
            # Login
            await login(page, cookies=cookies)
            logger.info("Logged in to LinkedIn successfully")
            
            # Search for candidates (returns summaries with indices)
            summaries = await search_candidates(page, job.query, max_results=None)
            total_candidates = len(summaries)
            
            logger.info(f"Found {total_candidates} candidates, now collecting URLs...")
            
            # Navigate to search results page
            import urllib.parse
            encoded_query = urllib.parse.quote(job.query)
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER"
            
            # Make sure we're on search results page
            await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3000)
            
            # Click through each result to get actual profile URLs
            collected_urls = []
            for idx, summary in enumerate(summaries, 1):
                try:
                    row_index = summary.get("index", idx - 1)
                    candidate_name = summary.get("candidate_name", f"Candidate {idx}")
                    
                    logger.info(f"Collecting URL {idx}/{total_candidates}: {candidate_name}")
                    
                    # Verify we're on search results page
                    current_url = page.url
                    if '/search/results/people/' not in current_url:
                        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
                        await page.wait_for_timeout(2000)
                    
                    # Get the clickable row
                    row = await get_result_row_locator(page, row_index)
                    
                    # Click the row to navigate to profile
                    try:
                        async with page.expect_navigation(timeout=30000, wait_until="domcontentloaded"):
                            await row.click()
                    except:
                        await row.click()
                        await page.wait_for_timeout(2000)
                    
                    await page.wait_for_timeout(1500)
                    
                    # Get the profile URL
                    profile_url = page.url
                    if '/in/' not in profile_url:
                        # Try to find URL in the page
                        try:
                            profile_link = page.locator('a[href*="/in/"]').first
                            profile_url = await profile_link.get_attribute("href")
                            if profile_url and not profile_url.startswith("http"):
                                profile_url = f"https://www.linkedin.com{profile_url}"
                        except:
                            profile_url = None
                    
                    # Update summary with actual URL
                    summary["profile_url"] = profile_url
                    collected_urls.append(summary)
                    
                    logger.info(f"Collected URL {idx}/{total_candidates}: {profile_url or 'Failed'}")
                    
                    # Update progress
                    update_job(job_id, processed_candidates=idx)
                    
                    # Navigate back to search results
                    await navigate_back_to_results(page)
                    await page.wait_for_timeout(1000)
                    
                    # Verify we're back on search results
                    current_url = page.url
                    if '/search/results/people/' not in current_url:
                        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
                        await page.wait_for_timeout(1000)
                    
                    # Small delay between URLs
                    if idx < total_candidates:
                        await page.wait_for_timeout(1000)
                        
                except Exception as e:
                    logger.error(f"Error collecting URL {idx} for job {job_id}: {e}")
                    # Still add the summary even if URL collection failed
                    summary["profile_url"] = None
                    collected_urls.append(summary)
                    update_job(job_id, processed_candidates=idx)
                    # Try to get back to results
                    try:
                        await navigate_back_to_results(page)
                    except:
                        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
                    continue
            
            # Store collected URLs
            urls_json = json.dumps(collected_urls)
            update_job(
                job_id,
                status="completed",
                phase="search",
                total_candidates=total_candidates,
                profile_urls=urls_json,
                finished_at=datetime.utcnow()
            )
            
            logger.info(f"Search completed: Collected {len([u for u in collected_urls if u.get('profile_url')])} URLs for job {job_id}")
    
    except Exception as e:
        error_message = str(e)
        logger.error(f"Search failed for job {job_id}: {error_message}")
        update_job(
            job_id,
            status="failed",
            finished_at=datetime.utcnow(),
            error_message=f"Search error: {error_message}"
        )

