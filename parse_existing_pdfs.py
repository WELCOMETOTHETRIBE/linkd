#!/usr/bin/env python3
"""Utility script to parse all existing PDFs in downloads folder that don't have JSON files yet"""
import os
from pathlib import Path
from app.config import settings
from app.pdf_parser import parse_linkedin_profile_pdf, save_profile_json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_existing_pdfs():
    """Parse all PDFs in downloads folder that don't have corresponding JSON files"""
    downloads_dir = Path(settings.DOWNLOAD_DIR)
    
    if not downloads_dir.exists():
        logger.error(f"Downloads directory does not exist: {downloads_dir}")
        return
    
    pdf_files = list(downloads_dir.glob("*.pdf"))
    logger.info(f"Found {len(pdf_files)} PDF files in {downloads_dir}")
    
    parsed_count = 0
    skipped_count = 0
    error_count = 0
    
    for pdf_path in pdf_files:
        json_path = pdf_path.with_suffix('.pdf').with_name(pdf_path.stem + '_parsed.json')
        
        # Skip if JSON already exists
        if json_path.exists():
            logger.info(f"⏭️  Skipping {pdf_path.name} - JSON already exists")
            skipped_count += 1
            continue
        
        try:
            logger.info(f"📄 Parsing {pdf_path.name}...")
            profile_data = parse_linkedin_profile_pdf(str(pdf_path))
            save_profile_json(profile_data, str(json_path))
            logger.info(f"✅ Created JSON: {json_path.name}")
            parsed_count += 1
        except Exception as e:
            logger.error(f"❌ Error parsing {pdf_path.name}: {e}")
            error_count += 1
    
    logger.info(f"\n📊 Summary:")
    logger.info(f"  ✅ Parsed: {parsed_count}")
    logger.info(f"  ⏭️  Skipped (already exists): {skipped_count}")
    logger.info(f"  ❌ Errors: {error_count}")


if __name__ == "__main__":
    parse_existing_pdfs()

