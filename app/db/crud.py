"""Database CRUD operations"""
from datetime import datetime
from sqlmodel import select, or_
from app.db.session import get_session
from app.db.models import ScrapeJob, CandidateDocument


def create_job(query: str) -> ScrapeJob:
    """Create a new scrape job"""
    job = ScrapeJob(query=query, status="pending")
    with get_session() as session:
        session.add(job)
        session.commit()
        session.refresh(job)
        return job


def get_job(job_id: int) -> ScrapeJob | None:
    """Get a job by ID"""
    with get_session() as session:
        return session.get(ScrapeJob, job_id)


def update_job(job_id: int, **kwargs) -> ScrapeJob | None:
    """Update job fields"""
    with get_session() as session:
        job = session.get(ScrapeJob, job_id)
        if not job:
            return None
        for key, value in kwargs.items():
            setattr(job, key, value)
        session.add(job)
        session.commit()
        session.refresh(job)
        return job


def increment_processed_candidates(job_id: int) -> None:
    """Safely increment processed_candidates count"""
    with get_session() as session:
        job = session.get(ScrapeJob, job_id)
        if job:
            job.processed_candidates += 1
            session.add(job)
            session.commit()


def list_jobs(limit: int = 100) -> list[ScrapeJob]:
    """List all jobs ordered by created_at desc"""
    with get_session() as session:
        statement = select(ScrapeJob).order_by(ScrapeJob.created_at.desc()).limit(limit)
        return list(session.exec(statement).all())


def create_candidate_document(candidate_data: dict) -> CandidateDocument:
    """Create a new candidate document"""
    candidate = CandidateDocument(**candidate_data)
    with get_session() as session:
        session.add(candidate)
        session.commit()
        session.refresh(candidate)
        return candidate


def get_candidate(candidate_id: int) -> CandidateDocument | None:
    """Get a candidate by ID"""
    with get_session() as session:
        return session.get(CandidateDocument, candidate_id)


def search_candidates(
    q: str | None = None,
    role: str | None = None,
    location: str | None = None,
    job_id: int | None = None,
    limit: int = 100
) -> list[CandidateDocument]:
    """Search candidates with filters"""
    with get_session() as session:
        statement = select(CandidateDocument)
        
        conditions = []
        if q:
            conditions.append(CandidateDocument.text_content.contains(q))
            conditions.append(CandidateDocument.candidate_name.contains(q))
        if role:
            conditions.append(CandidateDocument.role.contains(role))
        if location:
            conditions.append(CandidateDocument.location.contains(location))
        if job_id:
            conditions.append(CandidateDocument.job_id == job_id)
        
        if conditions:
            statement = statement.where(or_(*conditions))
        
        statement = statement.order_by(CandidateDocument.created_at.desc()).limit(limit)
        return list(session.exec(statement).all())

