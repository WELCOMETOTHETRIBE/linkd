"""PDF generation from pages and HTML"""
import os
from pathlib import Path
from playwright.async_api import Page
from app.config import settings

try:
    from weasyprint import HTML as WeasyHTML
    HAS_WEASYPRINT = True
except (ImportError, OSError) as e:
    # OSError occurs when system libraries (gobject, pango, etc.) are missing
    # ImportError occurs when weasyprint package itself is not installed
    HAS_WEASYPRINT = False
    import logging
    logger = logging.getLogger(__name__)
    logger.warning(f"WeasyPrint not available: {e}. PDF generation will use Playwright only.")

try:
    import pdfkit
    HAS_PDFKIT = True
except ImportError:
    HAS_PDFKIT = False


async def save_page_as_pdf(page: Page, pdf_path: str) -> None:
    """
    If running on Chromium, print current page to PDF.
    
    Args:
        page: Playwright page object (must be Chromium)
        pdf_path: Path where PDF should be saved
    """
    # Ensure directory exists
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    
    # Use Playwright's PDF generation (Chromium only)
    await page.pdf(
        path=pdf_path,
        format="A4",
        print_background=True,
        margin={
            "top": "1cm",
            "right": "1cm",
            "bottom": "1cm",
            "left": "1cm"
        }
    )


def html_to_pdf(html_path: str, pdf_path: str) -> None:
    """
    Convert an HTML file to PDF using WeasyPrint or pdfkit.
    
    Args:
        html_path: Path to HTML file
        pdf_path: Path where PDF should be saved
    """
    # Ensure directory exists
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    
    # Read HTML content
    with open(html_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    
    # Try WeasyPrint first (pure Python, no external dependencies)
    if HAS_WEASYPRINT:
        WeasyHTML(string=html_content).write_pdf(pdf_path)
        return
    
    # Fallback to pdfkit (requires wkhtmltopdf binary)
    if HAS_PDFKIT:
        pdfkit.from_file(html_path, pdf_path)
        return
    
    # If neither WeasyPrint nor pdfkit is available, raise a helpful error
    # In production (Railway), Playwright PDF generation should be used instead
    import logging
    logger = logging.getLogger(__name__)
    logger.error(
        "No PDF library available for HTML-to-PDF conversion. "
        "WeasyPrint requires system libraries (gobject, pango, etc.) that may not be available. "
        "Consider using Playwright's PDF generation (save_page_as_pdf) instead."
    )
    raise RuntimeError(
        "No PDF library available for HTML-to-PDF conversion. "
        "Use Playwright's save_page_as_pdf() method instead, or install WeasyPrint system dependencies."
    )

