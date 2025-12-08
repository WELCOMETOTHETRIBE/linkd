"""Candidate profile scraping logic"""
import os
from pathlib import Path
from datetime import datetime
from playwright.async_api import Page
from app.config import settings
from app.db.models import ScrapeJob
from app.html_parser import parse_candidate_profile_html
from app.pdf_generator import save_page_as_pdf, html_to_pdf
from app.pdf_parser import parse_linkedin_profile_pdf, save_profile_json
import logging

logger = logging.getLogger(__name__)


async def process_candidate_profile(
    page: Page,
    candidate_summary: dict,
    job: ScrapeJob,
    use_print_pdf: bool = True
) -> dict:
    """
    Process a candidate profile from the current page.
    Handles restricted profiles gracefully.
    """
    # Check if profile is restricted before processing
    try:
        page_text = await page.evaluate("() => document.body.innerText")
        restricted_indicators = [
            "You don't have access to this profile",
            "limited visibility",
            "outside your network",
            "grow your network",
            "This profile isn't available",
            "Profile unavailable"
        ]
        
        if any(indicator.lower() in page_text.lower() for indicator in restricted_indicators):
            logger.warning("Profile is restricted - cannot access full content")
            return {
                "candidate_name": candidate_summary.get("candidate_name", "Unknown"),
                "role": candidate_summary.get("role"),
                "location": candidate_summary.get("location"),
                "profile_url": candidate_summary.get("profile_url", ""),
                "pdf_path": None,
                "html_path": None,
                "json_path": None,
                "text_content": "Profile restricted - limited access",
                "error": "Profile restricted - outside network"
            }
    except:
        pass  # Continue processing if check fails
    """
    Visit candidate profile page and return a unified record.
    
    Args:
        page: Playwright page object
        candidate_summary: Dict with candidate_name, role, location, profile_url
        job: ScrapeJob instance
        use_print_pdf: Whether to use Chromium PDF printing (if available)
        
    Returns:
        Dict with keys:
        - candidate_name, role, location, profile_url
        - pdf_path: str | None
        - html_path: str
        - text_content: str
        - email: str | None
        - phone: str | None
    """
    profile_url = candidate_summary.get("profile_url", "")
    
    try:
        # Check if we're already on the profile page (from clicking)
        current_url = page.url
        is_already_on_profile = '/in/' in current_url and profile_url and '/in/' in profile_url
        
        if not is_already_on_profile and profile_url:
            # Navigate to profile page
            logger.info(f"Navigating to profile: {profile_url}")
            await page.goto(profile_url, wait_until="domcontentloaded", timeout=60000)
        else:
            logger.info(f"Already on profile page: {current_url}")
        
        await page.wait_for_timeout(2000)  # Wait for dynamic content
        
        # Check for restricted profile
        page_text = await page.evaluate("() => document.body.innerText")
        restricted_indicators = [
            "You don't have access to this profile",
            "limited visibility",
            "outside your network",
            "grow your network",
            "This profile isn't available",
            "Profile unavailable"
        ]
        
        if any(indicator.lower() in page_text.lower() for indicator in restricted_indicators):
            logger.warning("Profile is restricted - cannot access full content")
            return {
                "candidate_name": candidate_summary.get("candidate_name", "Unknown"),
                "role": candidate_summary.get("role"),
                "location": candidate_summary.get("location"),
                "profile_url": profile_url or current_url,
                "pdf_path": None,
                "html_path": None,
                "json_path": None,
                "text_content": "Profile restricted - limited access",
                "email": None,
                "phone": None,
            }
        
        # Get HTML content
        html = await page.content()
        
        # Generate safe filename from candidate name
        safe_name = "".join(c for c in candidate_summary.get("candidate_name", "unknown") 
                           if c.isalnum() or c in (' ', '-', '_')).strip()[:50]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_base = f"{safe_name}_{timestamp}".replace(" ", "_")
        
        # Save HTML
        html_path = os.path.join(settings.HTML_ARCHIVE_DIR, f"{filename_base}.html")
        os.makedirs(os.path.dirname(html_path), exist_ok=True)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        
        # Parse HTML to extract structured data
        parsed_data = parse_candidate_profile_html(html)
        
        # Generate PDF
        pdf_path = None
        if settings.BROWSER == "chromium" and use_print_pdf:
            try:
                pdf_path = os.path.join(settings.DOWNLOAD_DIR, f"{filename_base}.pdf")
                await save_page_as_pdf(page, pdf_path)
                logger.info(f"Generated PDF: {pdf_path}")
            except Exception as e:
                logger.warning(f"Failed to generate PDF via Chromium: {e}, falling back to HTML→PDF")
                use_print_pdf = False
        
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
                if profile_url and not parsed_pdf_data.get("personal_info", {}).get("profile_url"):
                    if "personal_info" not in parsed_pdf_data:
                        parsed_pdf_data["personal_info"] = {}
                    parsed_pdf_data["personal_info"]["profile_url"] = profile_url
                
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
        
        # Merge parsed data with summary data
        result = {
            "candidate_name": parsed_data.get("candidate_name") or candidate_summary.get("candidate_name", "Unknown"),
            "role": parsed_data.get("role") or candidate_summary.get("role"),
            "location": parsed_data.get("location") or candidate_summary.get("location"),
            "profile_url": profile_url,
            "pdf_path": pdf_path,
            "html_path": html_path,
            "json_path": json_path,  # Add JSON path to result
            "text_content": parsed_data.get("raw_text", ""),
            "email": parsed_data.get("email"),
            "phone": parsed_data.get("phone"),
            "parsed_pdf_data": parsed_pdf_data,  # Include parsed PDF data in result
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Error processing candidate {profile_url}: {e}")
        # Return minimal record with error info
        return {
            "candidate_name": candidate_summary.get("candidate_name", "Unknown"),
            "role": candidate_summary.get("role"),
            "location": candidate_summary.get("location"),
            "profile_url": profile_url,
            "pdf_path": None,
            "html_path": "",
            "json_path": None,
            "text_content": f"Error scraping profile: {str(e)}",
            "email": None,
            "phone": None,
        }

