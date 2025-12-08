#!/usr/bin/env python3
"""
Script to scrape multiple LinkedIn profile URLs and generate PDFs
"""
import asyncio
import logging
from app.browser import get_page
from app.auth import login
from app.url_scraper import scrape_url_to_pdf
from app.config import settings

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def scrape_urls(urls: list[str]):
    """Scrape multiple LinkedIn URLs"""
    # Try to get existing LinkedIn cookies
    cookies = None
    try:
        from app.db.linkedin_session import get_linkedin_cookies
        cookies = get_linkedin_cookies()
        if cookies:
            logger.info(f"Found {len(cookies)} LinkedIn session cookies")
    except Exception as e:
        logger.warning(f"Could not load LinkedIn cookies: {e}")
    
    async with get_page(settings.BROWSER, headless=True, cookies=cookies) as page:
        page.set_default_timeout(60000)
        page.set_default_navigation_timeout(60000)
        
        # Login to LinkedIn (will use cookies if available)
        logger.info("Logging in to LinkedIn...")
        await login(page, cookies=cookies)
        logger.info("Logged in successfully")
        
        results = []
        for idx, url in enumerate(urls, 1):
            try:
                logger.info(f"\n[{idx}/{len(urls)}] Scraping: {url}")
                result = await scrape_url_to_pdf(page, url, require_login=False)
                
                if result.get("error"):
                    logger.error(f"Error scraping {url}: {result['error']}")
                    results.append({"url": url, "status": "error", "error": result["error"]})
                else:
                    logger.info(f"✅ Success! PDF: {result.get('pdf_path')}")
                    logger.info(f"   JSON: {result.get('json_path')}")
                    results.append({
                        "url": url,
                        "status": "success",
                        "pdf_path": result.get("pdf_path"),
                        "json_path": result.get("json_path"),
                        "candidate_name": result.get("candidate_name")
                    })
                
                # Wait between requests to respect rate limits
                if idx < len(urls):
                    logger.info(f"Waiting {settings.SCRAPE_DELAY_SECONDS} seconds before next URL...")
                    await asyncio.sleep(settings.SCRAPE_DELAY_SECONDS)
                    
            except Exception as e:
                logger.error(f"Exception scraping {url}: {e}")
                results.append({"url": url, "status": "error", "error": str(e)})
        
        return results


async def main():
    urls = [
        "https://www.linkedin.com/in/asjqss",
        "https://www.linkedin.com/in/chunyansong",
        "https://www.linkedin.com/in/peterlidev",
        "https://www.linkedin.com/in/lhochstein"
    ]
    
    logger.info(f"Starting to scrape {len(urls)} URLs...")
    results = await scrape_urls(urls)
    
    logger.info("\n" + "="*60)
    logger.info("Scraping Summary:")
    logger.info("="*60)
    for result in results:
        if result["status"] == "success":
            logger.info(f"✅ {result['url']}")
            logger.info(f"   Candidate: {result.get('candidate_name', 'Unknown')}")
            logger.info(f"   PDF: {result.get('pdf_path', 'N/A')}")
        else:
            logger.error(f"❌ {result['url']}")
            logger.error(f"   Error: {result.get('error', 'Unknown error')}")
    
    success_count = sum(1 for r in results if r["status"] == "success")
    logger.info(f"\nCompleted: {success_count}/{len(urls)} successful")


if __name__ == "__main__":
    asyncio.run(main())

