#!/usr/bin/env python3
"""Clear all LinkedIn sessions from storage"""
from app.db.linkedin_session import clear_all_linkedin_sessions, _linkedin_sessions
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    session_count = len(_linkedin_sessions)
    logger.info(f"Found {session_count} LinkedIn sessions")
    
    if session_count > 0:
        clear_all_linkedin_sessions()
        logger.info("✅ All LinkedIn sessions cleared!")
    else:
        logger.info("No sessions to clear")

