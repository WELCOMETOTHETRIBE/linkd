"""Database models for ScrapeJob and CandidateDocument"""
from datetime import datetime
from sqlmodel import SQLModel, Field


class ScrapeJob(SQLModel, table=True):
    """Represents one scraping run"""
    id: int | None = Field(default=None, primary_key=True)
    query: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    status: str = "pending"  # pending, phase1_running, phase1_completed, phase2_running, phase2_completed, phase3_running, completed, failed
    phase: str = "phase1"  # phase1 (search), phase2 (collect URLs), phase3 (scrape URLs)
    total_candidates: int | None = None
    processed_candidates: int = 0
    profile_urls: str | None = None  # JSON array of profile URLs from phase 1
    error_message: str | None = None


class CandidateDocument(SQLModel, table=True):
    """Represents one scraped candidate profile"""
    id: int | None = Field(default=None, primary_key=True)
    job_id: int = Field(foreign_key="scrapejob.id")
    candidate_name: str
    role: str | None = None
    location: str | None = None
    email: str | None = None
    phone: str | None = None
    profile_url: str
    search_query: str
    pdf_path: str | None = None
    html_path: str
    json_path: str | None = None  # Path to parsed JSON file
    text_content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

