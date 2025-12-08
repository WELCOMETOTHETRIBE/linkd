#!/usr/bin/env python3
"""
Script to convert parsed LinkedIn profile JSON files to CSV format.
Reads all *_parsed.json files from the downloads directory and creates a CSV file.
"""

import json
import csv
import re
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional


def get_linkedin_url_from_json(data: Dict[str, Any]) -> Optional[str]:
    """Get LinkedIn URL from JSON data - check personal_info first, then try raw_text"""
    # First check if URL is stored in personal_info
    personal_info = data.get("personal_info", {})
    if personal_info.get("profile_url"):
        return personal_info["profile_url"]
    
    # Fall back to extracting from raw_text
    raw_text = data.get("raw_text", "")
    if raw_text:
        url_pattern = r'(https?://(?:www\.)?linkedin\.com/in/[^\s\)]+)'
        match = re.search(url_pattern, raw_text)
        if match:
            url = match.group(1)
            # Clean up URL (remove trailing characters that might not be part of URL)
            url = url.rstrip('.,;:!?)')
            return url
    
    return None


def get_linkedin_url_from_database(candidate_name: str, json_path: Path) -> Optional[str]:
    """Try to get LinkedIn URL from database by matching candidate name or JSON path"""
    try:
        from app.db.crud import search_candidates
        from app.db.session import get_session
        
        # Try to find candidate by name
        candidates = search_candidates(q=candidate_name, limit=10)
        for candidate in candidates:
            # Match by name (fuzzy match)
            if candidate.candidate_name and candidate_name:
                # Simple name matching - check if names are similar
                name_parts = candidate_name.lower().split()
                candidate_parts = candidate.candidate_name.lower().split()
                if any(part in candidate_parts for part in name_parts) or any(part in name_parts for part in candidate_parts):
                    if candidate.profile_url:
                        return candidate.profile_url
        
        # Try to match by JSON path (extract name from filename)
        json_filename = json_path.stem.replace("_parsed", "")
        # Try to find candidate with matching JSON path
        with get_session() as session:
            from app.db.models import CandidateDocument
            from sqlmodel import select
            statement = select(CandidateDocument).where(
                CandidateDocument.json_path.contains(json_filename)
            )
            candidates = list(session.exec(statement).all())
            if candidates and candidates[0].profile_url:
                return candidates[0].profile_url
    except Exception as e:
        # Database lookup failed, return None
        pass
    
    return None


def parse_duration(duration_str: str) -> tuple[Optional[int], Optional[int], Optional[int]]:
    """
    Parse duration string like "2022 - 2023 · 1 yr" or "Jun 2021 - Present · 4 yrs 7 mos"
    or "Feb 2025 - Nov 2025 · 10 mos"
    Returns: (start_year, end_year, years_in_role)
    """
    if not duration_str:
        return None, None, None
    
    # Extract years from patterns like "2022 - 2023" or "Jun 2021 - Present" or "Feb 2025 - Nov 2025"
    year_pattern = r'(\d{4})'
    years = re.findall(year_pattern, duration_str)
    
    start_year = int(years[0]) if len(years) > 0 else None
    end_year = int(years[1]) if len(years) > 1 else None
    
    # Check if it's "Present"
    is_present = "Present" in duration_str or "present" in duration_str
    if is_present:
        end_year = datetime.now().year
    
    # Calculate years in role from duration string
    years_in_role = None
    
    # First, try to extract explicit years (e.g., "1 yr", "4 yrs")
    if "yr" in duration_str or "yrs" in duration_str:
        year_match = re.search(r'(\d+)\s*(?:yr|yrs)', duration_str)
        if year_match:
            years_in_role = int(year_match.group(1))
            
            # If there are also months, add fractional years (e.g., "1 yr 2 mos" = 1.17 years, round to 1)
            month_match = re.search(r'(\d+)\s*(?:mos?|months?)', duration_str)
            if month_match:
                months = int(month_match.group(1))
                # Add fractional year (months / 12), but keep as integer years (round up if >= 6 months)
                if months >= 6:
                    years_in_role += 1
    
    # If no explicit years found, calculate from months only
    elif "mos" in duration_str or "mo" in duration_str:
        month_match = re.search(r'(\d+)\s*(?:mos?|months?)', duration_str)
        if month_match:
            months = int(month_match.group(1))
            
            # Try to calculate more accurately from date ranges if available
            try:
                # Try to parse month names from duration string (e.g., "Feb 2025 - Nov 2025")
                month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                              'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                month_pattern = r'([A-Za-z]{3})\s+(\d{4})'
                date_matches = re.findall(month_pattern, duration_str)
                
                if len(date_matches) >= 2:
                    start_month_name, start_yr = date_matches[0]
                    end_month_name, end_yr = date_matches[1]
                    
                    start_month = month_names.index(start_month_name) + 1 if start_month_name in month_names else 1
                    end_month = month_names.index(end_month_name) + 1 if end_month_name in month_names else 12
                    
                    # Calculate total months (inclusive of both start and end months)
                    total_months = (int(end_yr) - int(start_yr)) * 12 + (end_month - start_month) + 1
                    
                    # Convert to years (round up if >= 6 months in the fractional part)
                    years_in_role = total_months // 12
                    remaining_months = total_months % 12
                    if remaining_months >= 6:
                        years_in_role += 1
                elif is_present and start_year and len(date_matches) >= 1:
                    # For present positions, calculate from start to now
                    start_month_name, start_yr = date_matches[0]
                    start_month = month_names.index(start_month_name) + 1 if start_month_name in month_names else 1
                    now = datetime.now()
                    total_months = (now.year - int(start_yr)) * 12 + (now.month - start_month) + 1
                    years_in_role = total_months // 12
                    remaining_months = total_months % 12
                    if remaining_months >= 6:
                        years_in_role += 1
                else:
                    # Fall back to simple conversion: 10+ months = 1 year, 6-9 months = 1 year, <6 months = 0 years
                    years_in_role = 1 if months >= 6 else 0
            except (ValueError, IndexError, AttributeError):
                # Fall back to simple conversion based on months string
                years_in_role = 1 if months >= 6 else 0
    
    # If still no years calculated but we have start and end years, calculate from years
    if years_in_role is None and start_year and end_year:
        years_in_role = end_year - start_year
        # If it's a present position, calculate to current date
        if is_present:
            now = datetime.now()
            # Add fractional year if we're past mid-year
            if now.month >= 6:
                years_in_role += 1
    
    return start_year, end_year, years_in_role


def calculate_total_years_experience(experience_list: list) -> Optional[int]:
    """Calculate total years of full-time experience"""
    if not experience_list:
        return None
    
    total_years = 0
    for exp in experience_list:
        duration = exp.get("duration", "")
        if not duration:
            continue
        
        # Only count full-time positions
        company_info = exp.get("company_info", "")
        if company_info and "Full-time" not in company_info:
            continue
        
        # Extract years from duration
        start_year, end_year, years_in_role = parse_duration(duration)
        
        if years_in_role:
            total_years += years_in_role
        elif start_year and end_year:
            total_years += (end_year - start_year)
    
    return total_years if total_years > 0 else None


def get_current_company(experience_list: list, raw_text: str = "") -> tuple[Optional[str], Optional[str], Optional[int]]:
    """Get current company, job title, and years in current company"""
    if not experience_list:
        return None, None, None
    
    # First, try to find experience with "Present" in duration
    current_exp = None
    for exp in experience_list:
        duration = exp.get("duration", "")
        if duration and ("Present" in duration or "present" in duration):
            current_exp = exp
            break
    
    # If no "Present" entry found, check if first entry has a future end date (indicating current position)
    if not current_exp and experience_list:
        first_exp = experience_list[0]
        duration = first_exp.get("duration", "")
        if duration:
            # Check if end date is in the future (e.g., "Feb 2025 - Nov 2025")
            # Extract end year from duration
            year_pattern = r'(\d{4})'
            years = re.findall(year_pattern, duration)
            if years:
                end_year = int(years[-1])  # Last year in the string
                current_year = datetime.now().year
                # If end year is current year or future, it's likely the current position
                if end_year >= current_year:
                    current_exp = first_exp
    
    # Process the current experience if found
    if current_exp:
        exp = current_exp
        duration = exp.get("duration", "")
        company = exp.get("company") or ""
        title = exp.get("title") or ""
        description = exp.get("description") or ""
        
        # If company is null or empty, try to extract from description or raw_text
        if not company or len(company) < 2:
            # Look for company name patterns in description
            # Common pattern: "Company Name · Full-time" or "at Company Name"
            if description:
                company_patterns = [
                    r'([A-Z][a-zA-Z0-9\s&]+)\s+·\s+Full-time',
                    r'at\s+([A-Z][a-zA-Z0-9\s&]+)',
                    r'([A-Z][a-zA-Z0-9\s&]+)\s+·\s+Part-time',
                ]
                for pattern in company_patterns:
                    try:
                        match = re.search(pattern, description)
                        if match:
                            potential_company = match.group(1).strip()
                            if len(potential_company) > 2 and len(potential_company) < 50:
                                company = potential_company
                                break
                    except Exception:
                        continue
            
            # If still no company, try to find it in raw_text near the experience section
            if (not company or len(company) < 2) and raw_text and title:
                # Look for pattern like "Title at Company" or "Title\nCompany Name · Full-time"
                try:
                        # Pattern 1: "Title at Company"
                        pattern1 = rf'{re.escape(title)}\s+at\s+([A-Z][a-zA-Z0-9\s&]+)'
                        match1 = re.search(pattern1, raw_text, re.IGNORECASE)
                        if match1:
                            potential_company = match1.group(1).strip()
                            # Clean up - take only the first line if there are newlines
                            if '\n' in potential_company:
                                potential_company = potential_company.split('\n')[0].strip()
                            if len(potential_company) > 2 and len(potential_company) < 50:
                                company = potential_company
                        
                        # Pattern 2: "Title\nCompany Name · Full-time"
                        if not company or len(company) < 2:
                            pattern2 = rf'{re.escape(title)}[\\n\\s]+([A-Z][a-zA-Z0-9\\s&]+)\\s+·\\s+Full-time'
                            match2 = re.search(pattern2, raw_text, re.IGNORECASE)
                            if match2:
                                potential_company = match2.group(1).strip()
                                if '\n' in potential_company:
                                    potential_company = potential_company.split('\n')[0].strip()
                                if len(potential_company) > 2 and len(potential_company) < 50:
                                    company = potential_company
                        
                        # Pattern 3: Look for company name on the line after title in Experience section
                        if not company or len(company) < 2:
                            # Find Experience section and look for title followed by company
                            try:
                                exp_section = re.search(rf'Experience[\n\s]+.*?{re.escape(title)}[\n\s]+([A-Z][a-zA-Z0-9\s&]+)', raw_text, re.IGNORECASE | re.DOTALL)
                                if exp_section:
                                    potential_company = exp_section.group(1).strip()
                                    if '\n' in potential_company:
                                        potential_company = potential_company.split('\n')[0].strip()
                                    # Filter out common non-company words
                                    if (len(potential_company) > 2 and len(potential_company) < 50 and 
                                        not any(skip in potential_company.lower() for skip in ['full-time', 'part-time', 'present', 'mos', 'yrs', 'on-site', 'remote'])):
                                        company = potential_company
                            except Exception:
                                pass
                        
                        # Pattern 4: Look for "Title\nCompany · Full-time" pattern more broadly
                        if not company or len(company) < 2:
                            try:
                                # Simple pattern: title followed by newline, then company, then "· Full-time"
                                pattern4 = rf'{re.escape(title)}\n([A-Z][a-zA-Z0-9\s&]+)\s+·\s+Full-time'
                                match4 = re.search(pattern4, raw_text, re.IGNORECASE)
                                if match4:
                                    potential_company = match4.group(1).strip()
                                    if len(potential_company) > 2 and len(potential_company) < 50:
                                        company = potential_company
                            except Exception:
                                pass
                except Exception:
                    pass
        
        # Clean up title - skip if it's too long (probably a description)
        if title and len(title) > 50:
            title = ""
        
        # If title is empty or looks wrong, try to extract from description
        if not title or len(title) < 2:
            # Look for job title patterns
            if description:
                title_patterns = [
                    r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+at',
                    r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+·',
                ]
                for pattern in title_patterns:
                    try:
                        match = re.search(pattern, description)
                        if match:
                            potential_title = match.group(1).strip()
                            if 2 < len(potential_title) < 50:
                                title = potential_title
                                break
                    except Exception:
                        continue
        
        _, _, years = parse_duration(duration)
        return company, title, years
    
    # Fallback: If no "Present" entry found, try to extract from raw_text Experience section
    if raw_text:
        try:
            # Look for pattern in Experience section: "Title\nCompany · Full-time\n...Present"
            # More specific pattern that matches the actual format
            exp_section_match = re.search(r'Experience[\n\s]+(.*?)(?:Education|Skills|Show all)', raw_text, re.IGNORECASE | re.DOTALL)
            if exp_section_match:
                exp_text = exp_section_match.group(1)
                # Look for "Title\nCompany · Full-time\n...Present"
                present_pattern = r'([A-Z][a-zA-Z0-9\s&]+(?: [A-Z][a-zA-Z0-9\s&]+)*)\n([A-Z][a-zA-Z0-9\s&]+)\s+·\s+Full-time\n.*?Present'
                match = re.search(present_pattern, exp_text, re.IGNORECASE | re.DOTALL)
                if match:
                    potential_title = match.group(1).strip()
                    potential_company = match.group(2).strip()
                    # Validate - filter out invalid titles/companies
                    if (2 < len(potential_title) < 50 and 2 < len(potential_company) < 50 and
                        not any(skip in potential_company.lower() for skip in ['full-time', 'part-time', 'present', 'mos', 'yrs', 'on-site', 'remote']) and
                        not any(skip in potential_title.lower() for skip in ['show all', 'experience'])):
                        # Try to get years from the duration string
                        years_match = re.search(rf'{re.escape(potential_title)}.*?Present.*?(\d+)\s*(?:yr|yrs)', exp_text, re.IGNORECASE)
                        years = int(years_match.group(1)) if years_match else None
                        return potential_company, potential_title, years
        except Exception:
            pass
    
    return None, None, None


def get_previous_target_company(experience_list: list) -> tuple[Optional[str], Optional[str], Optional[int], Optional[int]]:
    """
    Get previous target company (second company in experience list, skipping current)
    Returns: (company, title, start_year, end_year)
    """
    if not experience_list or len(experience_list) < 2:
        return None, None, None, None
    
    # Find the first non-current position (skip positions with "Present")
    for i, exp in enumerate(experience_list[1:], 1):  # Start from index 1
        duration = exp.get("duration", "")
        if duration and ("Present" not in duration and "present" not in duration):
            company = exp.get("company", "")
            title = exp.get("title", "")
            
            # Skip if company/title look invalid
            if not company or len(company) < 2:
                continue
            if len(company) > 100:  # Probably not a company name
                continue
            
            start_year, end_year, _ = parse_duration(duration)
            return company, title, start_year, end_year
    
    # Fallback: just get the second item
    if len(experience_list) >= 2:
        prev_exp = experience_list[1]
        company = prev_exp.get("company", "")
        title = prev_exp.get("title", "")
        duration = prev_exp.get("duration", "")
        
        if company and len(company) < 100:
            start_year, end_year, _ = parse_duration(duration)
            return company, title, start_year, end_year
    
    return None, None, None, None


def get_previous_titles(experience_list: list) -> str:
    """Get all previous titles (excluding current)"""
    if not experience_list or len(experience_list) < 2:
        return ""
    
    titles = []
    for exp in experience_list[1:]:  # Skip first (current) position
        title = exp.get("title", "")
        if title and title not in titles:
            titles.append(title)
    
    return "; ".join(titles) if titles else ""


def extract_university_from_raw_text(raw_text: str, education_list: list) -> Optional[str]:
    """Try to extract university name from raw_text"""
    if not raw_text or not education_list:
        return None
    
    # Common university patterns
    university_patterns = [
        r'University of [A-Z][^\n]+',
        r'[A-Z][a-z]+ University[^\n]*',
        r'[A-Z]{2,} - [^\n]+',  # Like "DTU - Technical University"
        r'[A-Z][a-z]+ College[^\n]*',
        r'[A-Z][a-z]+ Institute[^\n]*',
    ]
    
    universities_found = []
    skip_words = ['contact', 'message', 'connect', 'follow', 'pioneer', 'robot', 'equipped', 'laser', 'scans', 'sonar', 'wheel', 'encoders']
    
    for pattern in university_patterns:
        matches = re.findall(pattern, raw_text)
        for match in matches:
            # Clean up the match
            match = match.strip()
            # Skip if it's too short, too long, or contains common non-university words
            if (5 < len(match) < 100 and 
                not any(skip in match.lower() for skip in skip_words) and
                any(word in match.lower() for word in ['university', 'college', 'institute', 'school', 'dtu', 'mit', 'stanford', 'harvard', 'berkeley'])):
                if match not in universities_found:
                    universities_found.append(match)
    
    # Also look for university names near "Education" section
    education_section = re.search(r'Education[\n\s]+([^\n]+)', raw_text, re.IGNORECASE)
    if education_section:
        edu_line = education_section.group(1).strip()
        # Extract potential university name (first substantial text before degree)
        parts = re.split(r'[\n|]', edu_line)
        for part in parts:
            part = part.strip()
            if (part and 5 < len(part) < 100 and 
                any(word in part.lower() for word in ['university', 'college', 'institute', 'school']) and
                not any(skip in part.lower() for skip in skip_words)):
                if part not in universities_found:
                    universities_found.append(part)
                break
    
    return "; ".join(universities_found[:2]) if universities_found else None


def get_education_info(education_list: list, raw_text: str = "") -> tuple[Optional[str], Optional[str], Optional[str], Optional[int]]:
    """
    Get education information
    Returns: (university, fields_of_study, degrees, undergrad_graduation_year)
    """
    if not education_list:
        return None, None, None, None
    
    universities = []
    fields = []
    degrees = []
    undergrad_year = None
    
    for edu in education_list:
        school = edu.get("school", "")
        field = edu.get("field_of_study", "")
        degree = edu.get("degree", "")
        date_range = edu.get("date_range", "")
        
        # Extract university name - try to find it in raw_text or use school field
        # School field might contain dates or other info, so we need to be careful
        if school:
            # If school is just a date range, skip it
            if not re.match(r'^\d{4}', school.strip()):
                # Check if it looks like a university name (has letters, not just numbers)
                if re.search(r'[A-Za-z]', school):
                    # Skip if it's clearly not a university name
                    skip_words = ['activities', 'societies', 'regents', 'chancellor', 'pioneer', 'robot', 'equipped', 'laser', 'scans', 'sonar', 'wheel', 'encoders']
                    if (not any(skip in school.lower() for skip in skip_words) and 
                        len(school) < 100 and
                        (any(word in school.lower() for word in ['university', 'college', 'institute', 'school']) or len(school.split()) <= 5)):
                        universities.append(school)
        
        if field:
            fields.append(field)
        
        if degree:
            degrees.append(degree)
        
        # Find undergrad graduation year (Bachelor's degree)
        if "Bachelor" in degree or "B.S." in degree or "B.A." in degree or "undergrad" in degree.lower():
            if date_range:
                years = re.findall(r'(\d{4})', date_range)
                if years:
                    undergrad_year = int(years[-1])  # Get the end year
            elif school:
                years = re.findall(r'(\d{4})', school)
                if years:
                    undergrad_year = int(years[-1])
    
    # If no universities found in school field, try to extract from raw_text
    if not universities and raw_text:
        extracted_uni = extract_university_from_raw_text(raw_text, education_list)
        if extracted_uni:
            # Filter out date ranges that might have been extracted
            if not re.match(r'^\d{4}', extracted_uni.strip()):
                universities.append(extracted_uni)
    
    # Also try to extract from raw_text even if we found some, to get better results
    if raw_text:
        extracted_uni = extract_university_from_raw_text(raw_text, education_list)
        if extracted_uni and extracted_uni not in universities:
            # Filter out date ranges
            if not re.match(r'^\d{4}', extracted_uni.strip()):
                universities.insert(0, extracted_uni)  # Prepend as it's likely more accurate
    
    # Filter out date ranges and invalid entries from universities
    filtered_universities = []
    for uni in universities:
        # Skip if it's a date range
        if re.match(r'^\d{4}', uni.strip()) or re.match(r'^Sep \d{4}', uni.strip()) or re.match(r'^\d{4} - \d{4}', uni.strip()):
            continue
        # Skip if it's too short or too long
        if len(uni.strip()) < 5 or len(uni.strip()) > 100:
            continue
        filtered_universities.append(uni)
    
    university = "; ".join(filtered_universities) if filtered_universities else None
    fields_of_study = "; ".join(fields) if fields else None
    degrees_str = "; ".join(degrees) if degrees else None
    
    return university, fields_of_study, degrees_str, undergrad_year


def is_valid_profile(data: Dict[str, Any]) -> bool:
    """Check if this is a valid LinkedIn profile (not a login page or error page)"""
    personal_info = data.get("personal_info", {})
    name = personal_info.get("name", "")
    
    # Filter out invalid profiles
    invalid_names = [
        "Join LinkedIn",
        "Accessibility User Agreement",
        "LinkedIn Member",
        "User Agreement"
    ]
    
    if any(invalid in name for invalid in invalid_names):
        return False
    
    # Check if there's actual experience or education data
    experience = data.get("experience", [])
    education = data.get("education", [])
    
    # If no structured data, check if raw_text has meaningful content
    if not experience and not education:
        raw_text = data.get("raw_text", "")
        location = personal_info.get("location", "")
        
        # If we have a valid name and location, and raw_text exists, accept it
        # (even if experience/education are empty - might be restricted profile)
        if name and len(name) > 2 and name not in invalid_names:
            if location and len(location) > 5:
                # Has name and location - likely a valid profile
                return True
            elif raw_text and len(raw_text) > 500:
                # Has name and substantial raw_text - likely a valid profile
                return True
        
        # If no raw_text or insufficient data, reject
        return False
    
    return True


def process_json_file(json_path: Path) -> Dict[str, Any]:
    """Process a single JSON file and extract all required fields"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Skip invalid profiles
    if not is_valid_profile(data):
        return None
    
    # Extract raw_text early for use throughout parsing
    raw_text = data.get("raw_text", "")
    
    # Extract LinkedIn URL - try JSON first, then database, then raw_text
    linkedin_url = get_linkedin_url_from_json(data)
    if not linkedin_url:
        # Try database lookup
        personal_info = data.get("personal_info", {})
        candidate_name = personal_info.get("name", "")
        if candidate_name:
            linkedin_url = get_linkedin_url_from_database(candidate_name, json_path)
    
    # Extract personal info
    personal_info = data.get("personal_info", {})
    full_name = personal_info.get("name", "")
    location = personal_info.get("location", "")
    
    # Clean up location - remove extra newlines and separate from employment/company data
    # First, try to extract complete location from raw_text (more reliable)
    if raw_text:
        # Look for location pattern in raw_text - usually appears after the name/headline
        # Pattern: "City, State, Country" format, specifically look for "New York, New York, United States" or similar
        location_patterns = [
            r'New York, New York, United States',
            r'([A-Z][a-zA-Z\s]+,\s+[A-Z][a-zA-Z\s]+,\s+United States)',
            r'([A-Z][a-zA-Z\s]+,\s+[A-Z][a-zA-Z\s]+,\s+[A-Z][a-zA-Z\s]+)',  # Generic City, State, Country
        ]
        for pattern in location_patterns:
            match = re.search(pattern, raw_text[:2000])  # Check first 2000 chars
            if match:
                potential_location = match.group(0) if match.lastindex is None else match.group(1)
                potential_location = potential_location.strip()
                # Validate it looks like a location (not too short, has proper structure)
                parts = potential_location.split(',')
                if (len(parts) >= 2 and 
                    len(potential_location) > 10 and
                    not any(skip in potential_location.lower() for skip in ['contact info', 'connections', 'connect message', 'he/him', 'she/her', 'they/them', 'him', 'her', 'sign in', 'message', 'more'])):
                    location = potential_location
                    break
    
    # Fallback to parsed location if raw_text extraction didn't work
    if not location or len(location.split(',')) < 2:
        parsed_location = personal_info.get("location", "")
        if parsed_location:
            # Remove newlines and clean up
            parsed_location = parsed_location.replace('\n', ' ').strip()
            
            # Split by newline if still present, or by common separators
            location_parts = [p.strip() for p in re.split(r'[\n\r]+', parsed_location) if p.strip()]
            
            # Also try splitting by multiple spaces or special patterns
            if not location_parts or len(location_parts) == 1:
                # Try to split on patterns that indicate separate fields
                parts = re.split(r'\s{2,}|\t+', parsed_location)
                location_parts = [p.strip() for p in parts if p.strip()]
            
            cleaned_locations = []
            for part in location_parts:
                part = part.strip()
                # Skip if it looks like a company name, university, or employment info
                skip_patterns = [
                    'university', 'college', 'treelab', 'nexus', 'pernambuco',
                    'full-time', 'part-time', 'contract', 'internship',
                    'software engineer', 'manager', 'director', 'lead',
                    'top content', 'people learning', 'jobs games', 'sign in',
                    'contact info', 'connections', 'connect message'
                ]
                
                if part and not any(skip in part.lower() for skip in skip_patterns):
                    # Check if it looks like a location (has comma or common location words)
                    if ',' in part or any(word in part.lower() for word in [
                        'california', 'united states', 'washington', 'new york', 
                        'texas', 'florida', 'massachusetts', 'boston', 'san francisco',
                        'los angeles', 'seattle', 'chicago', 'atlanta', 'miami'
                    ]):
                        # Additional validation: should have at least 2 comma-separated parts or be a known city/state
                        if ',' in part:
                            comma_parts = [p.strip() for p in part.split(',')]
                            if len(comma_parts) >= 2 and all(len(p) > 1 for p in comma_parts[:2]):
                                cleaned_locations.append(part)
                        elif len(part) > 5:  # Single location name (city or state)
                            cleaned_locations.append(part)
            
            if cleaned_locations:
                # Take the most complete location (longest or last one with commas)
                location = max(cleaned_locations, key=lambda x: (',' in x, len(x)))
            elif location_parts:
                # Use the last part that's not empty, but clean it
                last_part = location_parts[-1].strip()
                # Only use if it doesn't look like employment data
                if not any(skip in last_part.lower() for skip in ['full-time', 'part-time', 'engineer', 'manager', 'director']):
                    location = last_part
                else:
                    location = ""
            else:
                location = ""
    
    # Final cleanup: remove any remaining newlines and extra whitespace
    if location:
        location = ' '.join(location.split())  # Normalize whitespace
        # Remove any trailing/leading special characters that might have leaked in
        location = location.strip('.,;:!?()[]{}')
        
        # Remove company names, university names, and UI text that might have leaked into location
        # Common patterns: "CompanyName City, State" or "University City, State" or "UI Text City, State"
        # Split location and filter out parts that look like company/university names or UI text
        location_parts = location.split(',')
        if len(location_parts) > 1:
            # The first part might have company/university name or UI text
            first_part = location_parts[0].strip()
            
            # Check if first part looks like a company/university/UI text
            skip_keywords = [
                'university', 'college', 'technologies', 'technologies inc', 'inc.',
                'corp', 'corporation', 'ltd', 'llc', 'systems', 'solutions',
                'treelab', 'nexus', 'airbnb', 'google', 'microsoft', 'amazon',
                'meta', 'facebook', 'apple', 'netflix', 'uber', 'lyft',
                'top content', 'people learning', 'jobs games', 'sign in',
                'message', 'connect', 'more', 'contact info', 'southern california'
            ]
            
            # Check for multi-word skip patterns first (e.g., "Southern California", "Technical University")
            first_part_lower = first_part.lower()
            multi_word_skip_patterns = [
                'southern california', 'northern california', 'east coast', 'west coast',
                'technical university', 'university of', 'state university',
                'top content', 'people learning', 'jobs games', 'sign in', 'connect message',
                'can help you', 'lorin hochstein', 'hochstein lorin'
            ]
            
            for pattern in multi_word_skip_patterns:
                if pattern in first_part_lower:
                    # Remove the pattern and everything before it
                    pattern_index = first_part_lower.find(pattern)
                    if pattern_index == 0:
                        # Pattern is at the start, remove it
                        first_part = first_part[len(pattern):].strip()
                    else:
                        # Pattern is in the middle, remove everything up to and including it
                        first_part = first_part[pattern_index + len(pattern):].strip()
                    break
            
            # Split first part into words to check each word
            first_part_words = first_part.split()
            
            # If first part contains skip keywords, remove those words
            filtered_words = []
            skip_single_words = ['top', 'content', 'people', 'learning', 'jobs', 'games', 'sign', 'in', 'message', 'connect', 'more', 
                                'lorin', 'hochstein', 'rutgers', 'technical', 'university', 'denmark', 'treelab', 'nexus',
                                'of', 'can', 'help', 'you', 'the']
            
            # Remove leading "of" if it's the first word
            if first_part_words and first_part_words[0].lower() == 'of':
                first_part_words = first_part_words[1:]
            
            for i, word in enumerate(first_part_words):
                word_lower = word.lower()
                # Skip if word matches any skip keyword or looks like UI text
                if (any(keyword in word_lower for keyword in skip_keywords) or
                    word_lower in skip_single_words or
                    # Skip if it's a duplicate of the next word (e.g., "Lorin Lorin")
                    (i < len(first_part_words) - 1 and word_lower == first_part_words[i+1].lower())):
                    continue
                filtered_words.append(word)
            
            # Reconstruct first part
            if filtered_words:
                first_part = ' '.join(filtered_words)
                location = ','.join([first_part] + location_parts[1:]).strip()
            else:
                # All words were filtered, remove first part entirely
                location = ','.join(location_parts[1:]).strip()
            
            # Additional check: if first part is still too long or looks like a company name
            if location and ',' in location:
                remaining_first = location.split(',')[0].strip()
                if (len(remaining_first.split()) == 1 and len(remaining_first) > 15) or \
                   (not any(city_word in remaining_first.lower() for city_word in [
                       'city', 'beach', 'hills', 'springs', 'valley', 'park', 'port',
                       'san', 'santa', 'los', 'new', 'mount', 'lake', 'river', 'california',
                       'texas', 'florida', 'new york', 'washington', 'massachusetts'
                   ]) and len(remaining_first.split()) == 1 and remaining_first[0].isupper() and len(remaining_first) > 10):
                    # Remove the first part
                    location = ','.join(location.split(',')[1:]).strip()
        
        # Final validation: location should have at least one comma (City, State format)
        # or be a known major city
        if location and ',' not in location:
            # If no comma, check if it's a valid single location name
            major_cities = [
                'new york', 'los angeles', 'chicago', 'houston', 'phoenix',
                'philadelphia', 'san antonio', 'san diego', 'dallas', 'san jose',
                'austin', 'jacksonville', 'san francisco', 'indianapolis', 'columbus',
                'fort worth', 'charlotte', 'seattle', 'denver', 'washington'
            ]
            if location.lower() not in major_cities:
                # Not a major city, might be invalid - try to extract from raw_text again
                location = ""
    
    # Try to extract name from raw_text if the parsed name looks wrong
    invalid_names = ["Harvard Business Review", "User Agreement", "Accessibility", "Me For Business", "Rutgers University", "Connect Message More", "University", "College", "Nexus Lilia Tsalenk"]
    if not full_name or len(full_name) < 3 or any(invalid in full_name for invalid in invalid_names) or full_name.lower().endswith('university') or full_name.lower().endswith('college') or "Nexus" in full_name:
        # Try to find name in raw_text - usually appears on the line after "Home My Network Jobs Messaging Notifications Me For Business"
        # Pattern: "Me For Business\nFirstName LastName\n" or "Me For Business\nFirstName M.\n"
        name_patterns = [
            r'Me For Business\n([A-Z][a-z]+(?: [A-Z][a-zñóíéáú\.]+)+(?: [A-Z][a-zñóíéáú\.]+)?)\n',  # After "Me For Business" (allows single letter middle names like "S.")
            r'My Network Jobs Messaging[^\n]+\n([A-Z][a-z]+(?: [A-Z][a-zñóíéáú\.]+)+(?: [A-Z][a-zñóíéáú\.]+)?)\n',  # After LinkedIn header
            r'^([A-Z][a-z]+(?: [A-Z][a-zñóíéáú\.]+)+(?: [A-Z][a-zñóíéáú\.]+)?)\n',  # Name at start of line
        ]
        skip_phrases = ['home', 'network', 'jobs', 'messaging', 'notifications', 'me for business', 'user agreement', 'accessibility', 'rutgers university', 'university of', 'connect message more', 'he/him', 'she/her']
        
        for pattern in name_patterns:
            matches = re.finditer(pattern, raw_text[:1000])  # Check first 1000 chars
            for match in matches:
                potential_name = match.group(1).strip()
                # Validate it looks like a name (allow single letter middle names like "S.")
                name_parts = potential_name.split()
                if (3 < len(potential_name) < 50 and 
                    not any(skip in potential_name.lower() for skip in skip_phrases) and
                    len(name_parts) >= 2 and len(name_parts) <= 4 and
                    not potential_name.lower().startswith('head of') and
                    not potential_name.lower().startswith('director') and
                    not potential_name.lower().endswith('university') and
                    not potential_name.lower().endswith('college')):
                    full_name = potential_name
                    break
            if full_name and full_name != personal_info.get("name", "") and len(full_name) > 3:
                break
    
    # Extract experience
    experience_list = data.get("experience", [])
    current_company, current_title, years_in_current = get_current_company(experience_list, raw_text)
    prev_target_company, prev_title, prev_start_year, prev_end_year = get_previous_target_company(experience_list)
    previous_titles = get_previous_titles(experience_list)
    total_years = calculate_total_years_experience(experience_list)
    
    # Format tenure at previous target
    tenure_previous = ""
    if prev_start_year and prev_end_year:
        tenure_previous = f"{prev_start_year} to {prev_end_year}"
    elif prev_start_year:
        tenure_previous = str(prev_start_year)
    
    # Extract education
    education_list = data.get("education", [])
    university, fields_of_study, degrees, undergrad_year = get_education_info(education_list, raw_text)
    
    # Clean all string fields to remove newlines and normalize whitespace
    def clean_field(value):
        """Remove newlines and normalize whitespace in CSV fields"""
        if value is None:
            return ""
        if isinstance(value, (int, float)):
            return value
        # Convert to string and clean
        cleaned = str(value).replace('\n', ' ').replace('\r', ' ')
        # Normalize multiple spaces to single space
        cleaned = ' '.join(cleaned.split())
        return cleaned.strip()
    
    return {
        "Linkedin URL": linkedin_url or "",
        "Full Name": clean_field(full_name),
        "Current company": clean_field(current_company),
        "Job title": clean_field(current_title),
        "Years in current company": years_in_current if years_in_current else "",
        "Location": clean_field(location),
        "Previous target company": clean_field(prev_target_company),
        "Tenure at previous target (Year start to year end)": clean_field(tenure_previous),
        "Previous title(s)": clean_field(previous_titles),
        "Total Years full time experience": total_years if total_years else "",
        "University": clean_field(university),
        "Fields of Study": clean_field(fields_of_study),
        "Degrees": clean_field(degrees),
        "Year of Undergrad Graduation": undergrad_year if undergrad_year else ""
    }


def generate_csv_from_jsons(downloads_dir: Path | None = None) -> Path:
    """
    Generate CSV from all JSON files in downloads directory.
    Returns the path to the created CSV file.
    """
    if downloads_dir is None:
        downloads_dir = Path(__file__).parent / "downloads"
    
    if not downloads_dir.exists():
        print(f"Error: Downloads directory not found: {downloads_dir}")
        return
    
    # Find all parsed JSON files
    json_files = list(downloads_dir.glob("*_parsed.json"))
    
    if not json_files:
        print(f"No *_parsed.json files found in {downloads_dir}")
        return
    
    print(f"Found {len(json_files)} JSON files to process")
    
    # Process all JSON files
    rows = []
    for json_file in sorted(json_files):
        print(f"Processing: {json_file.name}")
        try:
            row = process_json_file(json_file)
            if row:  # Only add if it's a valid profile
                rows.append(row)
            else:
                print(f"  Skipped (invalid profile)")
        except Exception as e:
            print(f"Error processing {json_file.name}: {e}")
            continue
    
    if not rows:
        print("No data to write to CSV")
        return
    
    # Define CSV columns
    columns = [
        "Linkedin URL",
        "Full Name",
        "Current company",
        "Job title",
        "Years in current company",
        "Location",
        "Previous target company",
        "Tenure at previous target (Year start to year end)",
        "Previous title(s)",
        "Total Years full time experience",
        "University",
        "Fields of Study",
        "Degrees",
        "Year of Undergrad Graduation"
    ]
    
    # Write to CSV
    csv_path = downloads_dir.parent / "linkedin_profiles.csv"
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    
    print(f"\nSuccessfully created CSV file: {csv_path}")
    print(f"Total rows: {len(rows)}")
    
    return csv_path


def main():
    """Main function to process all JSON files and create CSV"""
    generate_csv_from_jsons()


if __name__ == "__main__":
    main()

