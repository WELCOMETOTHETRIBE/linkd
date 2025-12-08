"""CSV import functionality to populate CandidateDocument from CSV"""
import csv
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime
from app.db.crud import create_candidate_document, get_candidate
from app.db.session import get_session
from app.db.models import CandidateDocument
from sqlmodel import select

logger = logging.getLogger(__name__)


def import_csv_to_database(csv_path: Path, job_id: Optional[int] = None) -> dict:
    """
    Import candidates from CSV file into the database.
    
    Args:
        csv_path: Path to the CSV file
        job_id: Optional job ID to associate candidates with (if None, creates a default job)
    
    Returns:
        dict with import statistics
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")
    
    stats = {
        "total_rows": 0,
        "imported": 0,
        "updated": 0,
        "skipped": 0,
        "errors": []
    }
    
    # If no job_id provided, create a default job for CSV imports
    if job_id is None:
        from app.db.crud import create_job
        job = create_job(query="CSV Import")
        job_id = job.id
        logger.info(f"Created default job {job_id} for CSV import")
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        
        for row_num, row in enumerate(reader, start=2):  # Start at 2 (row 1 is header)
            stats["total_rows"] += 1
            
            try:
                # Extract data from CSV row
                linkedin_url = row.get("Linkedin URL", "").strip()
                full_name = row.get("Full Name", "").strip()
                current_company = row.get("Current company", "").strip()
                job_title = row.get("Job title", "").strip()
                location = row.get("Location", "").strip()
                
                # Skip rows with missing essential data
                if not linkedin_url or not full_name:
                    stats["skipped"] += 1
                    logger.warning(f"Row {row_num}: Skipping - missing LinkedIn URL or name")
                    continue
                
                # Check if candidate already exists (by LinkedIn URL)
                with get_session() as session:
                    statement = select(CandidateDocument).where(
                        CandidateDocument.profile_url == linkedin_url
                    )
                    existing = session.exec(statement).first()
                    
                    if existing:
                        # Update existing candidate
                        existing.candidate_name = full_name
                        existing.role = job_title or existing.role
                        existing.location = location or existing.location
                        existing.updated_at = datetime.utcnow()
                        session.add(existing)
                        session.commit()
                        stats["updated"] += 1
                        logger.info(f"Row {row_num}: Updated candidate {full_name}")
                    else:
                        # Create new candidate
                        candidate_data = {
                            "job_id": job_id,
                            "candidate_name": full_name,
                            "role": job_title,
                            "location": location,
                            "profile_url": linkedin_url,
                            "search_query": "CSV Import",
                            "html_path": "",  # CSV imports don't have HTML
                            "text_content": f"Name: {full_name}\nCompany: {current_company}\nTitle: {job_title}\nLocation: {location}\nLinkedIn: {linkedin_url}",
                            "created_at": datetime.utcnow(),
                            "updated_at": datetime.utcnow()
                        }
                        
                        candidate = create_candidate_document(candidate_data)
                        stats["imported"] += 1
                        logger.info(f"Row {row_num}: Imported candidate {full_name}")
                        
            except Exception as e:
                stats["errors"].append(f"Row {row_num}: {str(e)}")
                stats["skipped"] += 1
                logger.error(f"Row {row_num}: Error importing candidate: {e}")
    
    logger.info(f"CSV import completed: {stats['imported']} imported, {stats['updated']} updated, {stats['skipped']} skipped")
    return stats

