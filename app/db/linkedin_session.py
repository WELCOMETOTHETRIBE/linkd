"""Store and retrieve LinkedIn session cookies"""
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# In-memory storage (in production, use Redis or database)
_linkedin_sessions = {}


def save_linkedin_session(session_id: str, cookies: list) -> None:
    """Save LinkedIn session cookies"""
    _linkedin_sessions[session_id] = cookies
    logger.info(f"Saved LinkedIn session for {session_id}")


def get_linkedin_session(session_id: str) -> Optional[list]:
    """Get LinkedIn session cookies"""
    return _linkedin_sessions.get(session_id)


def clear_linkedin_session(session_id: str) -> None:
    """Clear LinkedIn session for a specific session_id"""
    if session_id in _linkedin_sessions:
        _linkedin_sessions.pop(session_id, None)
        logger.info(f"Cleared LinkedIn session for session_id: {session_id}")
    else:
        logger.info(f"No session found for session_id: {session_id}")


def clear_all_linkedin_sessions() -> None:
    """Clear all LinkedIn sessions (use with caution)"""
    count = len(_linkedin_sessions)
    _linkedin_sessions.clear()
    logger.info(f"Cleared all {count} LinkedIn sessions")

