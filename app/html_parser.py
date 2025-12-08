"""HTML parsing for candidate profiles"""
from bs4 import BeautifulSoup
import re


def parse_candidate_profile_html(html: str) -> dict:
    """
    Parse the candidate page HTML to structured fields.
    
    Args:
        html: HTML content of candidate profile page
        
    Returns:
        Dict with keys:
        - candidate_name: str
        - role: str | None
        - location: str | None
        - email: str | None
        - phone: str | None
        - raw_text: str (full visible text)
    """
    soup = BeautifulSoup(html, "html.parser")
    
    # Remove script and style elements
    for script in soup(["script", "style"]):
        script.decompose()
    
    # Extract raw text
    raw_text = soup.get_text(separator=" ", strip=True)
    
    # Try to extract candidate name
    # Common patterns: h1, h2, .name, .candidate-name, [data-name]
    candidate_name = "Unknown"
    name_selectors = [
        "h1",
        "h2",
        ".name",
        ".candidate-name",
        "[data-name]",
        ".profile-name",
        ".full-name"
    ]
    for selector in name_selectors:
        elem = soup.select_one(selector)
        if elem:
            candidate_name = elem.get_text(strip=True)
            break
    
    # Try to extract role/title
    role = None
    role_selectors = [
        ".role",
        ".title",
        ".position",
        ".job-title",
        "[data-role]",
        ".current-role"
    ]
    for selector in role_selectors:
        elem = soup.select_one(selector)
        if elem:
            role = elem.get_text(strip=True)
            break
    
    # Try to extract location
    location = None
    location_selectors = [
        ".location",
        ".city",
        ".address",
        "[data-location]",
        ".residence"
    ]
    for selector in location_selectors:
        elem = soup.select_one(selector)
        if elem:
            location = elem.get_text(strip=True)
            break
    
    # Extract email using regex
    email = None
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    email_matches = re.findall(email_pattern, raw_text)
    if email_matches:
        email = email_matches[0]
    
    # Extract phone using regex
    phone = None
    phone_patterns = [
        r'\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # US format
        r'\+?\d{1,3}[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}'  # International
    ]
    for pattern in phone_patterns:
        phone_matches = re.findall(pattern, raw_text)
        if phone_matches:
            phone = phone_matches[0].strip()
            break
    
    return {
        "candidate_name": candidate_name,
        "role": role,
        "location": location,
        "email": email,
        "phone": phone,
        "raw_text": raw_text
    }

