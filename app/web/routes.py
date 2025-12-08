"""FastAPI routes for web dashboard"""
import os
from pathlib import Path
from fastapi import APIRouter, Request, Form, Query, HTTPException, BackgroundTasks, Depends
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from app.db.crud import (
    create_job, get_job, list_jobs, get_candidate, search_candidates
)
from app.workflow_phase1 import run_search_and_collect_urls
from app.workflow_phase3 import run_phase3_scrape_urls
from app.config import settings
from app.browser import get_page
from app.auth import login as browser_login
from app.url_scraper import scrape_url_to_pdf
from app.pdf_parser import parse_linkedin_profile_pdf, save_profile_json
# Dashboard has no authentication - removed auth checks
import csv
import io
import asyncio
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/web/templates")


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Home page with job creation form"""
    # Ensure session_id exists
    if not request.session.get("session_id"):
        import secrets
        request.session["session_id"] = secrets.token_urlsafe(16)
    
    # Check session cookies first
    linkedin_connected = bool(request.session.get("linkedin_cookies"))
    
    # If not in session, check global storage
    if not linkedin_connected:
        from app.db.linkedin_session import get_linkedin_session
        session_id = request.session.get("session_id")
        cookies = get_linkedin_session(session_id)
        if cookies:
            import json
            request.session["linkedin_cookies"] = json.dumps(cookies)
            linkedin_connected = True
    
    recent_jobs = list_jobs(limit=10)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "recent_jobs": recent_jobs,
        "linkedin_connected": linkedin_connected
    })


@router.post("/jobs")
async def create_scrape_job(
    request: Request, 
    background_tasks: BackgroundTasks, 
    query: str = Form(...)
):
    """Create a new scrape job and start Phase 1 (search) in background"""
    try:
        if not query or not query.strip():
            raise HTTPException(status_code=400, detail="Search query cannot be empty")
        
        # Create job in database
        try:
            job = create_job(query.strip())
            logger.info(f"Created job {job.id} with query: {query}")
        except Exception as e:
            logger.error(f"Failed to create job in database: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise HTTPException(status_code=500, detail=f"Failed to create job: {str(e)}")
        
        # Start search and URL collection automatically
        try:
            background_tasks.add_task(run_search_and_collect_urls, job.id)
            logger.info(f"Added search and URL collection background task for job {job.id}")
        except Exception as e:
            logger.error(f"Failed to add search task for job {job.id}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # Update job status to failed
            from app.db.crud import update_job
            try:
                update_job(job.id, status="failed", error_message=f"Failed to start search: {str(e)}")
            except:
                pass
            raise HTTPException(status_code=500, detail=f"Failed to start search: {str(e)}")
        
        return RedirectResponse(url=f"/jobs/{job.id}", status_code=303)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error creating scrape job: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Error creating job: {str(e)}")


@router.post("/jobs/{job_id}/scrape")
async def start_scraping(
    request: Request,
    background_tasks: BackgroundTasks,
    job_id: int
):
    """Start scraping profile URLs using Quick PDF Scrape"""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot start scraping. Job status must be 'completed' (URLs collected), but is '{job.status}'"
        )
    
    if not job.profile_urls:
        raise HTTPException(
            status_code=400,
            detail="No profile URLs found. Please wait for search to complete."
        )
    
    # Start scraping URLs
    background_tasks.add_task(run_phase3_scrape_urls, job_id)
    return RedirectResponse(url=f"/jobs/{job_id}", status_code=303)


@router.get("/jobs", response_class=HTMLResponse)
async def jobs_list(request: Request, partial: bool = Query(False)):
    """List all jobs"""
    jobs = list_jobs(limit=100)
    
    # If partial request (for AJAX refresh), return just the table body
    if partial:
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=templates.get_template("jobs.html").render(
            request=request,
            jobs=jobs
        ))
    
    return templates.TemplateResponse("jobs.html", {
        "request": request,
        "jobs": jobs
    })


@router.get("/jobs/{job_id}", response_class=HTMLResponse)
async def job_detail(request: Request, job_id: int):
    """Job detail page"""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Parse profile URLs if available (now contains summary objects with profile_url field)
    profile_urls = []
    if job.profile_urls:
        try:
            import json
            profile_urls = json.loads(job.profile_urls)
            # profile_urls is a list of summary dicts, each with profile_url field
        except:
            pass
    
    # Get candidates for this job
    candidates = search_candidates(job_id=job_id)
    
    return templates.TemplateResponse("job_detail.html", {
        "request": request,
        "job": job,
        "candidates": candidates,
        "profile_urls": profile_urls
    })


@router.get("/jobs/{job_id}/status", response_class=HTMLResponse)
async def job_status(request: Request, job_id: int):
    """HTMX endpoint for job status updates"""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return templates.TemplateResponse("job_status_fragment.html", {
        "request": request,
        "job": job
    })


@router.get("/jobs/{job_id}/status-stream")
async def job_status_stream(job_id: int):
    """Server-Sent Events stream for real-time job status updates"""
    from fastapi.responses import StreamingResponse
    import json
    import asyncio
    
    async def event_generator():
        last_status = None
        last_processed = None
        
        while True:
            job = get_job(job_id)
            if not job:
                yield f"data: {json.dumps({'error': 'Job not found'})}\n\n"
                break
            
            # Only send update if status or progress changed
            if job.status != last_status or job.processed_candidates != last_processed:
                data = {
                    "status": job.status,
                    "phase": job.phase,
                    "processed_candidates": job.processed_candidates,
                    "total_candidates": job.total_candidates,
                    "error_message": job.error_message,
                    "finished_at": job.finished_at.isoformat() if job.finished_at else None
                }
                yield f"data: {json.dumps(data)}\n\n"
                last_status = job.status
                last_processed = job.processed_candidates
                
                # Stop streaming if job is completed or failed
                if job.status in ["completed", "failed"]:
                    break
            
            await asyncio.sleep(2)  # Poll every 2 seconds
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/jobs/{job_id}/logs")
async def job_logs_stream(job_id: int):
    """Server-Sent Events stream for real-time log updates"""
    from fastapi.responses import StreamingResponse
    import json
    import asyncio
    import os
    
    async def log_generator():
        log_file = "server.log"
        if not os.path.exists(log_file):
            yield f"data: {json.dumps({'log': 'Log file not found'})}\n\n"
            return
        
        # Read last 100 lines and then tail
        try:
            with open(log_file, 'r') as f:
                lines = f.readlines()
                # Send last 50 lines that match this job
                for line in lines[-100:]:
                    if str(job_id) in line:
                        yield f"data: {json.dumps({'log': line.strip()})}\n\n"
        except:
            pass
        
        # Now tail new lines
        import subprocess
        process = subprocess.Popen(
            ["tail", "-f", "-n", "0", log_file],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        
        try:
            for line in iter(process.stdout.readline, ''):
                if line and str(job_id) in line:
                    yield f"data: {json.dumps({'log': line.strip()})}\n\n"
        except:
            pass
        finally:
            try:
                process.terminate()
            except:
                pass
    
    return StreamingResponse(log_generator(), media_type="text/event-stream")


@router.get("/candidates", response_class=HTMLResponse)
async def candidates_list(
    request: Request,
    q: str | None = Query(None),
    role: str | None = Query(None),
    location: str | None = Query(None),
    job_id: int | None = Query(None)
):
    """List candidates with filters"""
    candidates = search_candidates(q=q, role=role, location=location, job_id=job_id)
    jobs = list_jobs(limit=100)  # For job filter dropdown
    
    # Check if CSV file exists
    csv_path = Path("linkedin_profiles.csv")
    csv_exists = csv_path.exists()
    
    return templates.TemplateResponse("candidates.html", {
        "request": request,
        "candidates": candidates,
        "jobs": jobs,
        "csv_exists": csv_exists,
        "filters": {
            "q": q or "",
            "role": role or "",
            "location": location or "",
            "job_id": job_id
        }
    })


@router.post("/candidates/import-csv")
async def import_csv_candidates(request: Request):
    """Import candidates from CSV file"""
    try:
        from app.db.csv_import import import_csv_to_database
        from pathlib import Path
        
        csv_path = Path("linkedin_profiles.csv")
        if not csv_path.exists():
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": "CSV file not found: linkedin_profiles.csv"}
            )
        
        stats = import_csv_to_database(csv_path)
        
        return JSONResponse(content={
            "success": True,
            "message": f"Imported {stats['imported']} candidates, updated {stats['updated']}, skipped {stats['skipped']}",
            "stats": stats
        })
    except Exception as e:
        logger.error(f"Error importing CSV: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@router.get("/candidates/{candidate_id}", response_class=HTMLResponse)
async def candidate_detail(request: Request, candidate_id: int):
    """Candidate detail page"""
    candidate = get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    return templates.TemplateResponse("candidate_detail.html", {
        "request": request,
        "candidate": candidate
    })


@router.get("/candidates/{candidate_id}/pdf")
async def serve_pdf(candidate_id: int):
    """Serve candidate PDF file"""
    candidate = get_candidate(candidate_id)
    if not candidate or not candidate.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    
    if not os.path.exists(candidate.pdf_path):
        raise HTTPException(status_code=404, detail="PDF file not found on disk")
    
    return FileResponse(
        candidate.pdf_path,
        media_type="application/pdf",
        filename=f"{candidate.candidate_name}.pdf"
    )


@router.get("/scrape-url")
async def scrape_url_endpoint(
    request: Request,
    url: str = Query(None, description="URL of the candidate profile to scrape (single)"),
    urls: str = Query(None, description="Comma-separated URLs to scrape (multiple)"),
    return_pdf: bool = Query(True, description="Return PDF directly (True) or JSON response (False)")
):
    """
    Scrape one or more URLs and generate PDFs.
    
    Usage:
    - Single URL: GET /scrape-url?url=https://example.com/profile/123
    - Multiple URLs: GET /scrape-url?urls=https://example.com/profile/123,https://example.com/profile/456
    - Return JSON: GET /scrape-url?url=...&return_pdf=false
    """
    # Handle multiple URLs
    if urls:
        url_list = [u.strip() for u in urls.split(",") if u.strip()]
        if not url_list:
            raise HTTPException(status_code=400, detail="No valid URLs provided")
        
        # Process multiple URLs - reuse the scraping logic
        results = []
        for url_item in url_list:
            try:
                # Get cookies (same logic as scrape_single_url)
                cookies = None
                if request.session.get("linkedin_cookies"):
                    try:
                        import json
                        cookies = json.loads(request.session.get("linkedin_cookies"))
                    except Exception as e:
                        logger.warning(f"Failed to parse cookies from session: {e}")
                
                if not cookies:
                    from app.db.linkedin_session import get_linkedin_session
                    session_id = request.session.get("session_id", "default")
                    cookies = get_linkedin_session(session_id)
                    if cookies:
                        import json
                        request.session["linkedin_cookies"] = json.dumps(cookies)
                
                # Scrape the URL
                async with get_page(settings.BROWSER, headless=True, cookies=cookies) as page:
                    page.set_default_timeout(60000)
                    page.set_default_navigation_timeout(60000)
                    
                    # Navigate and scrape
                    await page.goto(url_item, wait_until="domcontentloaded", timeout=60000)
                    await page.wait_for_timeout(3000)
                    
                    result = await scrape_url_to_pdf(page, url_item, require_login=False)
                    
                    if result["error"]:
                        results.append({"url": url_item, "error": result["error"]})
                    else:
                        results.append({
                            "success": True,
                            "url": url_item,
                            "pdf_path": result["pdf_path"],
                            "html_path": result["html_path"],
                            "json_path": result.get("json_path"),
                            "candidate_name": result["candidate_name"],
                            "pdf_url": f"/scrape-url/pdf?path={result['pdf_path']}" if result["pdf_path"] else None
                        })
            except Exception as e:
                logger.error(f"Error processing URL {url_item}: {e}")
                results.append({"url": url_item, "error": str(e)})
        
        return JSONResponse(content={
            "success": True,
            "count": len(results),
            "results": results
        })
    
    # Single URL handling
    if not url:
        raise HTTPException(status_code=400, detail="Either 'url' or 'urls' parameter is required")
    
    return await scrape_single_url(request, url, return_pdf)


async def scrape_single_url(
    request: Request,
    url: str,
    return_pdf: bool = True
):
    """
    Helper function to scrape a single URL.
    """
    try:
        # Get stored LinkedIn cookies from session if available
        cookies = None
        if request.session.get("linkedin_cookies"):
            try:
                import json
                cookies = json.loads(request.session.get("linkedin_cookies"))
                logger.info(f"Retrieved {len(cookies)} cookies from session")
            except Exception as e:
                logger.warning(f"Failed to parse cookies from session: {e}")
        
        # Also try global session storage
        if not cookies:
            from app.db.linkedin_session import get_linkedin_session
            session_id = request.session.get("session_id", "default")
            cookies = get_linkedin_session(session_id)
            if cookies:
                logger.info(f"Retrieved {len(cookies)} cookies from global storage for session_id: {session_id}")
                # Sync to session
                import json
                request.session["linkedin_cookies"] = json.dumps(cookies)
        
        if not cookies:
            logger.warning("No LinkedIn cookies found. Scraping may fail without authentication.")
        
        # Launch browser with cookies (cookies are added to context in get_page)
        async with get_page(settings.BROWSER, headless=True, cookies=cookies) as page:
            # Set longer timeout for page operations
            page.set_default_timeout(60000)  # 60 seconds
            page.set_default_navigation_timeout(60000)
            
            # Navigate directly to the profile URL first to check if cookies work
            logger.info(f"Navigating to profile URL: {url}")
            try:
                # Try navigation with multiple wait strategies
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    logger.info("Page loaded (domcontentloaded)")
                except:
                    # Fallback: try with load event
                    try:
                        await page.goto(url, wait_until="load", timeout=60000)
                        logger.info("Page loaded (load event)")
                    except:
                        # Last resort: just navigate without waiting
                        await page.goto(url, timeout=60000)
                        logger.info("Page navigation completed (no wait)")
                
                # Wait a bit for dynamic content, but don't wait for networkidle (can be slow)
                await page.wait_for_timeout(5000)  # Wait 5 seconds for content
                
                # Check if we're on a login page (cookies didn't work)
                current_url = page.url
                logger.info(f"Current URL after navigation: {current_url}")
                
                # Check for various LinkedIn states
                page_title = await page.title()
                logger.info(f"Page title: {page_title}")
                
                if "linkedin.com/login" in current_url or "login" in current_url.lower() or "sign in" in page_title.lower():
                    logger.warning("Redirected to login page - cookies may be expired or invalid")
                    # Try to login with credentials if available
                    if settings.INTERNAL_SITE_USERNAME and settings.INTERNAL_SITE_PASSWORD:
                        logger.info("Attempting login with credentials...")
                        from app.auth import login as linkedin_login
                        await linkedin_login(page, cookies=None)  # Don't pass cookies again, already in context
                        # Navigate back to the profile URL
                        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                        await page.wait_for_timeout(3000)
                    else:
                        raise Exception("LinkedIn cookies expired and no credentials configured. Please reconnect LinkedIn.")
                elif "challenge" in current_url.lower() or "security" in current_url.lower():
                    logger.warning("LinkedIn security challenge detected")
                    raise Exception("LinkedIn security challenge detected. Please try again or reconnect LinkedIn.")
                else:
                    logger.info(f"Successfully accessed profile URL: {current_url}")
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Error navigating to URL: {error_msg}")
                # Check if it's a timeout
                if "timeout" in error_msg.lower() or "exceeded" in error_msg.lower():
                    # Try to get current state
                    try:
                        current_url = page.url
                        page_title = await page.title()
                        logger.info(f"Timeout occurred. Current URL: {current_url}, Title: {page_title}")
                        # If we're on the right domain, continue anyway
                        if "linkedin.com" in current_url and "/in/" in current_url:
                            logger.info("Despite timeout, we appear to be on the profile page. Continuing...")
                        else:
                            raise Exception(f"Navigation timeout. Current URL: {current_url}. This may indicate LinkedIn is blocking the request or cookies are invalid.")
                    except:
                        raise Exception(f"Navigation timeout: {error_msg}")
                else:
                    raise
            
            # Scrape the URL (don't require login check since we already verified)
            result = await scrape_url_to_pdf(page, url, require_login=False)
            
            if result["error"]:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=500,
                    content={"error": result["error"], "url": url}
                )
            
            if not return_pdf:
                # Return JSON response with file paths
                from fastapi.responses import JSONResponse
                response_data = {
                    "success": True,
                    "url": url,
                    "pdf_path": result["pdf_path"],
                    "html_path": result["html_path"],
                    "json_path": result.get("json_path"),
                    "candidate_name": result["candidate_name"],
                    "pdf_url": f"/scrape-url/pdf?path={result['pdf_path']}" if result["pdf_path"] else None,
                    "json_url": f"/parse-pdf?pdf_path={result['pdf_path']}" if result.get("pdf_path") else None
                }
                # Include parsed PDF data if available
                if result.get("parsed_pdf_data"):
                    response_data["parsed_data"] = result["parsed_pdf_data"]
                return JSONResponse(content=response_data)
            
            # Return PDF directly
            if result["pdf_path"] and os.path.exists(result["pdf_path"]):
                return FileResponse(
                    result["pdf_path"],
                    media_type="application/pdf",
                    filename=f"{result['candidate_name']}.pdf"
                )
            else:
                raise HTTPException(
                    status_code=500,
                    detail="PDF generation failed"
                )
                
    except Exception as e:
        from fastapi.responses import JSONResponse
        if return_pdf:
            raise HTTPException(status_code=500, detail=str(e))
        return JSONResponse(
            status_code=500,
            content={"error": str(e), "url": url}
        )


@router.get("/scrape-url/pdf")
async def serve_scraped_pdf(path: str = Query(..., description="Path to PDF file")):
    """Serve a PDF file by path (for security, validate path is in downloads directory)"""
    # Security: ensure path is within downloads directory
    abs_path = os.path.abspath(path)
    abs_downloads = os.path.abspath(settings.DOWNLOAD_DIR)
    
    if not abs_path.startswith(abs_downloads):
        raise HTTPException(status_code=403, detail="Invalid path")
    
    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="PDF not found")
    
    return FileResponse(
        abs_path,
        media_type="application/pdf",
        filename=os.path.basename(abs_path)
    )


@router.get("/parse-pdf")
async def parse_pdf_endpoint(
    pdf_path: str = Query(..., description="Path to PDF file to parse"),
    save_json: bool = Query(False, description="Save parsed JSON to file")
):
    """
    Parse a LinkedIn profile PDF and return structured JSON data.
    
    Usage:
    - GET /parse-pdf?pdf_path=downloads/candidate.pdf
    - GET /parse-pdf?pdf_path=downloads/candidate.pdf&save_json=true
    """
    try:
        # Security: ensure path is within downloads directory or html_pages
        abs_path = os.path.abspath(pdf_path)
        abs_downloads = os.path.abspath(settings.DOWNLOAD_DIR)
        abs_html = os.path.abspath(settings.HTML_ARCHIVE_DIR) if hasattr(settings, 'HTML_ARCHIVE_DIR') else None
        
        if not abs_path.startswith(abs_downloads):
            if abs_html and not abs_path.startswith(abs_html):
                raise HTTPException(status_code=403, detail="PDF path must be in downloads or html_pages directory")
        
        if not os.path.exists(abs_path):
            raise HTTPException(status_code=404, detail="PDF file not found")
        
        # Parse the PDF
        logger.info(f"Parsing PDF: {abs_path}")
        profile_data = parse_linkedin_profile_pdf(abs_path)
        
        # Optionally save JSON file
        if save_json:
            json_path = abs_path.replace(".pdf", "_parsed.json")
            save_profile_json(profile_data, json_path)
            profile_data["extraction_metadata"]["json_path"] = json_path
        
        from fastapi.responses import JSONResponse
        return JSONResponse(content=profile_data)
        
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error parsing PDF {pdf_path}: {e}")
        raise HTTPException(status_code=500, detail=f"Error parsing PDF: {str(e)}")


@router.get("/candidates/{candidate_id}/parse")
async def parse_candidate_pdf(candidate_id: int):
    """
    Parse the PDF for a specific candidate and return structured JSON.
    
    Usage:
    - GET /candidates/123/parse
    """
    candidate = get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    if not candidate.pdf_path:
        raise HTTPException(status_code=404, detail="No PDF available for this candidate")
    
    if not os.path.exists(candidate.pdf_path):
        raise HTTPException(status_code=404, detail="PDF file not found on disk")
    
    try:
        logger.info(f"Parsing PDF for candidate {candidate_id}: {candidate.pdf_path}")
        profile_data = parse_linkedin_profile_pdf(candidate.pdf_path)
        
        from fastapi.responses import JSONResponse
        return JSONResponse(content=profile_data)
        
    except Exception as e:
        logger.error(f"Error parsing PDF for candidate {candidate_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Error parsing PDF: {str(e)}")


@router.get("/export")
async def export_candidates(
    q: str | None = Query(None),
    role: str | None = Query(None),
    location: str | None = Query(None),
    job_id: int | None = Query(None),
    format: str = Query("csv")
):
    """Export candidates as CSV or JSON"""
    candidates = search_candidates(q=q, role=role, location=location, job_id=job_id)
    
    if format == "json":
        import json
        from fastapi.responses import JSONResponse
        return JSONResponse(content=[
            {
                "id": c.id,
                "candidate_name": c.candidate_name,
                "role": c.role,
                "location": c.location,
                "email": c.email,
                "phone": c.phone,
                "profile_url": c.profile_url,
                "created_at": c.created_at.isoformat() if c.created_at else None
            }
            for c in candidates
        ])
    
    # CSV export
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        "ID", "Name", "Role", "Location", "Email", "Phone",
        "Profile URL", "Job ID", "Created At"
    ])
    
    # Write rows
    for c in candidates:
        writer.writerow([
            c.id,
            c.candidate_name,
            c.role or "",
            c.location or "",
            c.email or "",
            c.phone or "",
            c.profile_url,
            c.job_id,
            c.created_at.isoformat() if c.created_at else ""
        ])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=candidates.csv"}
    )

