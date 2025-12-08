"""Direct URL scraping without job workflow"""
import os
from datetime import datetime
from playwright.async_api import Page
from app.config import settings
from app.html_parser import parse_candidate_profile_html
from app.pdf_generator import save_page_as_pdf, html_to_pdf
from app.pdf_parser import parse_linkedin_profile_pdf, save_profile_json
import logging

logger = logging.getLogger(__name__)


async def scrape_url_to_pdf(
    page: Page,
    url: str,
    require_login: bool = True
) -> dict:
    """
    Scrape a single URL and generate PDF.
    
    Args:
        page: Playwright page object
        url: URL to scrape
        require_login: Whether to check/login before scraping
        
    Returns:
        Dict with keys:
        - pdf_path: str | None
        - html_path: str
        - text_content: str
        - candidate_name: str
        - error: str | None
    """
    try:
        # Navigate to URL (should already be navigated, but handle if not)
        logger.info(f"Scraping URL: {url}")
        current_url = page.url
        
        # Only navigate if we're not already on the URL
        if url not in current_url:
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except:
                # Fallback: just navigate without strict waiting
                await page.goto(url, timeout=60000)
        
        # Wait for content to load (but don't wait for networkidle - can be very slow)
        await page.wait_for_timeout(5000)  # Wait 5 seconds for dynamic content
        
        # Try to wait for main content to appear
        try:
            # Wait for profile header or main content
            await page.wait_for_selector("main, .profile, [data-test-id='profile'], .pv-profile-section", timeout=10000)
            logger.info("Profile content detected")
        except:
            logger.warning("Profile content selector not found, continuing anyway")
        
        # Get HTML content
        html = await page.content()
        
        # Parse HTML to extract candidate name
        parsed_data = parse_candidate_profile_html(html)
        candidate_name = parsed_data.get("candidate_name", "unknown")
        
        # Generate safe filename
        safe_name = "".join(c for c in candidate_name 
                           if c.isalnum() or c in (' ', '-', '_')).strip()[:50]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_base = f"{safe_name}_{timestamp}".replace(" ", "_")
        
        # Save HTML
        html_path = os.path.join(settings.HTML_ARCHIVE_DIR, f"{filename_base}.html")
        os.makedirs(os.path.dirname(html_path), exist_ok=True)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        
        # Generate PDF
        pdf_path = None
        if settings.BROWSER == "chromium":
            try:
                pdf_path = os.path.join(settings.DOWNLOAD_DIR, f"{filename_base}.pdf")
                await save_page_as_pdf(page, pdf_path)
                logger.info(f"Generated PDF: {pdf_path}")
            except Exception as e:
                logger.warning(f"Failed to generate PDF via Chromium: {e}, falling back to HTML→PDF")
        
        if not pdf_path:
            # Fallback: HTML to PDF
            try:
                pdf_path = os.path.join(settings.DOWNLOAD_DIR, f"{filename_base}.pdf")
                html_to_pdf(html_path, pdf_path)
                logger.info(f"Generated PDF from HTML: {pdf_path}")
            except Exception as e:
                logger.error(f"Failed to generate PDF from HTML: {e}")
                pdf_path = None
        
        # Automatically parse PDF and generate JSON if PDF was created
        json_path = None
        parsed_pdf_data = None
        if pdf_path and os.path.exists(pdf_path):
            try:
                logger.info(f"Parsing PDF to extract structured data: {pdf_path}")
                parsed_pdf_data = parse_linkedin_profile_pdf(pdf_path)
                
                # Add profile_url to parsed data if we have it
                if url and not parsed_pdf_data.get("personal_info", {}).get("profile_url"):
                    if "personal_info" not in parsed_pdf_data:
                        parsed_pdf_data["personal_info"] = {}
                    parsed_pdf_data["personal_info"]["profile_url"] = url
                
                # Save JSON file
                json_path = pdf_path.replace(".pdf", "_parsed.json")
                save_profile_json(parsed_pdf_data, json_path)
                logger.info(f"Generated JSON from PDF: {json_path}")
                
                # Update CSV file with all JSON data
                try:
                    from json_to_csv import generate_csv_from_jsons
                    from pathlib import Path
                    csv_path = generate_csv_from_jsons(Path(settings.DOWNLOAD_DIR))
                    logger.info(f"Updated CSV file: {csv_path}")
                except Exception as csv_error:
                    logger.warning(f"Failed to update CSV file: {csv_error}")
                    # Continue - CSV update is not critical
            except Exception as e:
                logger.warning(f"Failed to parse PDF or generate JSON: {e}")
                # Continue without JSON - not critical
        
        return {
            "pdf_path": pdf_path,
            "html_path": html_path,
            "json_path": json_path,  # Add JSON path to result
            "text_content": parsed_data.get("raw_text", ""),
            "candidate_name": candidate_name,
            "parsed_pdf_data": parsed_pdf_data,  # Include parsed PDF data in result
            "error": None
        }
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error scraping URL {url}: {error_msg}")
        return {
            "pdf_path": None,
            "html_path": None,
            "json_path": None,
            "text_content": "",
            "candidate_name": "Unknown",
            "error": error_msg
        }

