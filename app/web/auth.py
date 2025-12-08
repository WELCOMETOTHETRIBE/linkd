"""Authentication utilities and dependencies"""
from fastapi import Request, HTTPException
from typing import Optional

def get_current_user(request: Request) -> dict:
    """
    Get current authenticated user from session.
    Raises HTTPException if not authenticated.
    """
    user = request.session.get("user")
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
        )
    return user


def get_optional_user(request: Request) -> Optional[dict]:
    """Get current user if authenticated, None otherwise"""
    return request.session.get("user")


