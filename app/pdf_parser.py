"""PDF parsing for LinkedIn candidate profiles"""
import re
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False
    logging.warning("pdfplumber not installed. PDF parsing will not work.")

logger = logging.getLogger(__name__)


def parse_linkedin_profile_pdf(pdf_path: str) -> Dict[str, Any]:
    """
    Parse a LinkedIn profile PDF and extract comprehensive candidate information.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Dict with comprehensive candidate profile data including:
        - personal_info: name, headline, location, profile_url
        - activity: followers, connections
        - experience: list of work experiences with details
        - education: list of education entries
        - skills: list of skills with endorsements
        - recommendations: list of recommendations
        - interests: companies, groups, causes
        - certifications: list of certifications
        - languages: list of languages
        - projects: list of projects
        - publications: list of publications
        - volunteer_experience: list of volunteer work
        - courses: list of courses
        - honors_awards: list of honors and awards
        - organizations: list of organizations
        - patents: list of patents
        - test_scores: list of test scores
        - raw_text: full extracted text
    """
    if not HAS_PDFPLUMBER:
        raise RuntimeError("pdfplumber is required for PDF parsing. Install with: pip install pdfplumber")
    
    if not Path(pdf_path).exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")
    
    profile_data = {
        "personal_info": {},
        "activity": {},
        "experience": [],
        "education": [],
        "skills": [],
        "recommendations": [],
        "interests": {
            "companies": [],
            "groups": [],
            "causes": []
        },
        "certifications": [],
        "languages": [],
        "projects": [],
        "publications": [],
        "volunteer_experience": [],
        "courses": [],
        "honors_awards": [],
        "organizations": [],
        "patents": [],
        "test_scores": [],
        "raw_text": "",
        "extraction_metadata": {
            "pdf_path": pdf_path,
            "extracted_at": datetime.utcnow().isoformat(),
            "pages_processed": 0
        }
    }
    
    all_text = []
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            profile_data["extraction_metadata"]["pages_processed"] = len(pdf.pages)
            
            # Extract text from all pages
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    all_text.append(text)
            
            # Combine all text
            full_text = "\n".join(all_text)
            profile_data["raw_text"] = full_text
            
            # Parse different sections
            _parse_personal_info(full_text, profile_data)
            _parse_activity(full_text, profile_data)
            _parse_experience(full_text, profile_data)
            _parse_education(full_text, profile_data)
            _parse_skills(full_text, profile_data)
            _parse_recommendations(full_text, profile_data)
            _parse_interests(full_text, profile_data)
            _parse_certifications(full_text, profile_data)
            _parse_languages(full_text, profile_data)
            _parse_projects(full_text, profile_data)
            _parse_publications(full_text, profile_data)
            _parse_volunteer_experience(full_text, profile_data)
            _parse_courses(full_text, profile_data)
            _parse_honors_awards(full_text, profile_data)
            _parse_organizations(full_text, profile_data)
            _parse_patents(full_text, profile_data)
            _parse_test_scores(full_text, profile_data)
            
    except Exception as e:
        logger.error(f"Error parsing PDF {pdf_path}: {e}")
        raise
    
    return profile_data


def _parse_personal_info(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract personal information from the profile"""
    lines = text.split('\n')
    
    # Find name - look for a line that's just a name (2-4 words, capitalized)
    # Skip navigation elements like "Home My Network Jobs"
    for i, line in enumerate(lines):
        line = line.strip()
        # Skip common navigation/UI elements
        if any(skip in line for skip in ['Home', 'My Network', 'Jobs', 'Messaging', 'Notifications', 'For Business', 'Connect', 'Message', 'More', 'Show all']):
            continue
        
        # Look for name pattern: First Last or First Middle Last (2-4 capitalized words)
        name_match = re.match(r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})$', line)
        if name_match:
            # Check if next line might be headline/role (not a section header)
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                # If next line is short and doesn't look like a section, it might be headline
                if len(next_line) < 100 and not re.match(r'^(Experience|Education|Skills|Activity|Recommendations|Interests)', next_line, re.IGNORECASE):
                    profile_data["personal_info"]["name"] = line
                    # Next line might be headline
                    if len(next_line) > 5 and len(next_line) < 200:
                        profile_data["personal_info"]["headline"] = next_line
                else:
                    profile_data["personal_info"]["name"] = line
            else:
                profile_data["personal_info"]["name"] = line
            break
    
    # Extract headline - look for "Talent at Company" or similar patterns
    headline_patterns = [
        r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+at\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',  # "Talent at Human Capital"
        r'(Director|Manager|Senior|Lead|Head|Chief|VP|President|Engineer|Developer|Designer|Analyst|Consultant|Specialist|Recruiter|Coordinator|Associate|Intern|Co-Founder|Founder)[^\n]{0,100}',
    ]
    
    for pattern in headline_patterns:
        match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
        if match:
            headline = match.group(0).strip()
            if len(headline) > 5 and len(headline) < 200 and headline not in profile_data.get("personal_info", {}).values():
                if not profile_data["personal_info"].get("headline"):
                    profile_data["personal_info"]["headline"] = headline
                break
    
    # Extract location - look for "City, State, Country" or "City, State"
    # Usually appears after name/headline, before Activity or Experience
    location_patterns = [
        r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',  # City, State, Country
        r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+)',  # City, State
        r'(Greater\s+[A-Z][a-z]+\s+Area)',  # Greater X Area
    ]
    
    # Find location in first 1000 characters (usually near the top)
    text_start = text[:1000]
    locations_found = []
    for pattern in location_patterns:
        matches = re.finditer(pattern, text_start)
        for match in matches:
            location = match.group(1).strip()
            # Filter out common false positives
            if (len(location) > 5 and 
                not any(skip in location for skip in ['Contact info', 'connections']) and
                ',' in location):  # Must have a comma
                # Prefer "City, State, Country" format
                if ', ' in location and location.count(',') >= 2:
                    profile_data["personal_info"]["location"] = location
                    break
                else:
                    locations_found.append(location)
        if profile_data["personal_info"].get("location"):
            break
    
    # If no full location found, use the first valid one
    if not profile_data["personal_info"].get("location") and locations_found:
        # Prefer locations that don't look like company names or other data
        for loc in locations_found:
            if not any(skip in loc.lower() for skip in ['united states', 'massachusetts boston']):
                profile_data["personal_info"]["location"] = loc
                break
        # If still none, use first
        if not profile_data["personal_info"].get("location"):
            profile_data["personal_info"]["location"] = locations_found[0]
    
    # Extract profile URL if present
    url_pattern = r'(https?://(?:www\.)?linkedin\.com/in/[^\s\)]+)'
    match = re.search(url_pattern, text)
    if match:
        profile_data["personal_info"]["profile_url"] = match.group(1)


def _parse_activity(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract activity information (followers, connections)"""
    # Extract followers
    followers_pattern = r'(\d{1,3}(?:,\d{3})*)\s+followers?'
    match = re.search(followers_pattern, text, re.IGNORECASE)
    if match:
        followers_str = match.group(1).replace(',', '')
        try:
            profile_data["activity"]["followers"] = int(followers_str)
        except ValueError:
            pass
    
    # Extract connections (if visible)
    connections_pattern = r'(\d{1,3}(?:,\d{3})*)\s+connections?'
    match = re.search(connections_pattern, text, re.IGNORECASE)
    if match:
        connections_str = match.group(1).replace(',', '')
        try:
            profile_data["activity"]["connections"] = int(connections_str)
        except ValueError:
            pass


def _parse_experience(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract work experience entries"""
    # Find the Experience section
    experience_section = _extract_section(text, "Experience", ["Education", "Skills", "Recommendations", "Interests"])
    
    if not experience_section:
        return
    
    lines = experience_section.split('\n')
    current_entry = None
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        if not line:
            i += 1
            continue
        
        # Check if this line is a job title (contains common job title keywords)
        title_keywords = r'(Director|Manager|Senior|Lead|Head|Chief|VP|President|Engineer|Developer|Designer|Analyst|Consultant|Specialist|Recruiter|Coordinator|Associate|Intern|Co-Founder|Founder|Talent|Operations)'
        
        if re.search(title_keywords, line, re.IGNORECASE) and len(line) < 150:
            # Save previous entry if exists
            if current_entry and current_entry.get("title"):
                profile_data["experience"].append(current_entry)
            
            # Start new entry
            current_entry = {
                "title": line,
                "company": None,
                "duration": None,
                "company_info": None,
                "description": None,
                "location": None
            }
            
            # Look ahead for company name (next non-empty line)
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            
            if j < len(lines):
                next_line = lines[j].strip()
                
                # Check if next line is a date/duration pattern
                date_pattern = r'([A-Z][a-z]{2}\s+\d{4}\s+-\s+(?:Present|[A-Z][a-z]{2}\s+\d{4})|[A-Z][a-z]{2}\s+\d{4}\s+-\s+[A-Z][a-z]{2}\s+\d{4}|\d+\s+(?:yrs?|mos?|years?|months?))'
                if re.search(date_pattern, next_line):
                    current_entry["duration"] = next_line
                    # Company should be on the line before the title (if it exists)
                    # Or check if title contains "at"
                    if 'at' in line.lower():
                        parts = line.split('at', 1)
                        if len(parts) == 2:
                            current_entry["title"] = parts[0].strip()
                            current_entry["company"] = parts[1].strip()
                    # Check line before title
                    elif i > 0:
                        k = i - 1
                        while k >= 0 and not lines[k].strip():
                            k -= 1
                        if k >= 0:
                            prev_line = lines[k].strip()
                            # Skip if it's another title or section header
                            if (len(prev_line) < 150 and 
                                not re.search(title_keywords, prev_line, re.IGNORECASE) and
                                not re.match(r'^(Experience|Education|Skills)', prev_line, re.IGNORECASE) and
                                not re.search(date_pattern, prev_line)):
                                current_entry["company"] = prev_line
                else:
                    # Next line is likely company name
                    if (len(next_line) < 200 and 
                        not re.match(r'^(Experience|Education|Skills|Recommendations)', next_line, re.IGNORECASE) and
                        not re.search(date_pattern, next_line)):
                        # Check if it contains employment type (Full-time, Part-time, etc.)
                        if '·' in next_line:
                            parts = next_line.split('·')
                            current_entry["company"] = parts[0].strip()
                            if len(parts) > 1:
                                current_entry["company_info"] = '·'.join(parts[1:]).strip()
                        else:
                            current_entry["company"] = next_line
                        
                        # Check if line after that is duration
                        k = j + 1
                        while k < len(lines) and not lines[k].strip():
                            k += 1
                        if k < len(lines):
                            duration_line = lines[k].strip()
                            if re.search(date_pattern, duration_line):
                                current_entry["duration"] = duration_line
                                i = k  # Skip duration line
                                continue
            
            # Look for company info in description (YC batch, Series info, etc.)
            # This will be processed after we collect the description
        
        elif current_entry:
            # This might be description or additional info
            # Skip if it looks like a date or next entry
            if re.search(r'^(Experience|Education|Skills|Recommendations)', line, re.IGNORECASE):
                break
            
            if not re.search(r'([A-Z][a-z]{2}\s+\d{4}\s+-\s+(?:Present|[A-Z][a-z]{2}\s+\d{4}))', line):
                # Check if this line contains company info (YC, Series, etc.)
                yc_match = re.search(r'\(YC\s+[A-Z]?\d+\)', line)
                series_match = re.search(r'(Series\s+[A-Z]|IPO|backed\s+by)', line, re.IGNORECASE)
                
                if yc_match or series_match:
                    # This is company info, not description
                    if current_entry.get("company_info"):
                        current_entry["company_info"] += " " + line
                    else:
                        current_entry["company_info"] = line
                else:
                    # Accumulate as description
                    if current_entry.get("description"):
                        current_entry["description"] += " " + line
                    else:
                        current_entry["description"] = line
        
        i += 1
    
    # Add last entry
    if current_entry and current_entry.get("title"):
        profile_data["experience"].append(current_entry)


def _parse_education(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract education entries"""
    education_section = _extract_section(text, "Education", ["Experience", "Skills", "Recommendations", "Interests", "Certifications"])
    
    if not education_section:
        return
    
    lines = education_section.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        if not line:
            i += 1
            continue
        
        # Look for degree pattern
        degree_pattern = r'(Bachelor|Master|PhD|Doctor|Associate|Certificate|Diploma|B\.S\.|B\.A\.|M\.S\.|M\.A\.|Ph\.D\.|B\.S|B\.A|M\.S|M\.A)'
        
        if re.search(degree_pattern, line, re.IGNORECASE):
            education_entry = {
                "degree": None,
                "school": None,
                "field_of_study": None,
                "date_range": None,
                "description": None
            }
            
            # Parse the degree line - format is often "Degree, Field of Study" or "Degree, Field, School"
            # Example: "Bachelor of Science (B.S.), Health Science, Business Management"
            if ',' in line:
                parts = [p.strip() for p in line.split(',')]
                education_entry["degree"] = parts[0]
                
                # Check if there's a field of study (usually second part if it doesn't look like a school)
                if len(parts) > 1:
                    # Field of study is usually shorter and doesn't contain "University" or "College"
                    second_part = parts[1]
                    if len(second_part) < 50 and not re.search(r'(University|College|School|Institute|UMass|MIT|Harvard|Stanford)', second_part, re.IGNORECASE):
                        # This is likely field of study
                        education_entry["field_of_study"] = second_part
                        if len(parts) > 2:
                            # Third part might be another field or school
                            third_part = parts[2]
                            if re.search(r'(University|College|School|Institute|UMass|MIT|Harvard|Stanford)', third_part, re.IGNORECASE):
                                education_entry["school"] = third_part
                            else:
                                # Might be another field, combine with first field
                                education_entry["field_of_study"] = second_part + ", " + third_part
                    else:
                        # Second part is likely the school
                        education_entry["school"] = second_part
            else:
                # Try to split by "in" or "at"
                if ' in ' in line.lower():
                    parts = re.split(r'\s+in\s+', line, 1, flags=re.IGNORECASE)
                    education_entry["degree"] = parts[0].strip()
                    education_entry["field_of_study"] = parts[1].strip() if len(parts) > 1 else None
                elif ' at ' in line.lower():
                    parts = re.split(r'\s+at\s+', line, 1, flags=re.IGNORECASE)
                    education_entry["degree"] = parts[0].strip()
                    education_entry["school"] = parts[1].strip() if len(parts) > 1 else None
                else:
                    education_entry["degree"] = line
            
            # Look for school name in next lines
            if not education_entry.get("school"):
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines):
                    next_line = lines[j].strip()
                    # Check if it's a school name (contains University, College, etc. or is a known school)
                    if re.search(r'(University|College|School|Institute|UMass|MIT|Harvard|Stanford)', next_line, re.IGNORECASE) or len(next_line) < 100:
                        education_entry["school"] = next_line
                        i = j  # Skip school line
            
            # Look for date range
            date_pattern = r'(\d{4}\s+-\s+\d{4}|\d{4})'
            date_match = re.search(date_pattern, education_section[i:min(i+200, len(education_section))])
            if date_match:
                education_entry["date_range"] = date_match.group(1)
            
            profile_data["education"].append(education_entry)
        
        i += 1


def _parse_skills(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract skills"""
    skills_section = _extract_section(text, "Skills", ["Experience", "Education", "Recommendations", "Interests", "Certifications"])
    
    if not skills_section:
        return
    
    lines = skills_section.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line or len(line) < 2:
            continue
        
        # Skip UI elements
        if any(skip in line for skip in ['Show all', 'Endorsed by', 'who is', 'endorsements', 'Show', 'all']):
            continue
        
        # Pattern: Skill Name (X endorsements) or just Skill Name
        skill_match = re.match(r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*(?:\s+[A-Z][a-z]+)*)(?:\s+\((\d+)\s+endorsements?\))?$', line)
        
        if skill_match:
            skill_name = skill_match.group(1).strip()
            endorsements = int(skill_match.group(2)) if skill_match.group(2) else None
            
            # Filter out common false positives
            if len(skill_name) > 2 and skill_name not in ['Start', 'Endorsed', 'Show', 'All', 'More']:
                # Check if already added
                if not any(s["name"] == skill_name for s in profile_data["skills"]):
                    profile_data["skills"].append({
                        "name": skill_name,
                        "endorsements": endorsements
                    })
    
    # If still no skills, try to find common skill keywords
    if not profile_data["skills"]:
        skill_keywords = [
            r'\b(?:Python|JavaScript|Java|C\+\+|React|Angular|Vue|Node\.js|SQL|AWS|Azure|Docker|Kubernetes|Git|Linux|Machine Learning|AI|Data Science|Recruiting|Talent Acquisition|HR|Sales|Marketing|Design|Engineering|Management|Leadership|Networking|Start-ups)\b',
        ]
        
        for keyword_pattern in skill_keywords:
            matches = re.finditer(keyword_pattern, skills_section, re.IGNORECASE)
            for match in matches:
                skill_name = match.group(0)
                if not any(s["name"].lower() == skill_name.lower() for s in profile_data["skills"]):
                    profile_data["skills"].append({
                        "name": skill_name,
                        "endorsements": None
                    })


def _parse_recommendations(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract recommendations"""
    recommendations_section = _extract_section(text, "Recommendations", ["Experience", "Education", "Skills", "Interests"])
    
    if not recommendations_section:
        return
    
    # Recommendations usually have: Name, Title, Date, Text
    # Pattern: Name - Title, Date\nText
    recommendation_pattern = r'([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+-\s+([^\n]+?),\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})\s+([^\n]+(?:\n[^\n]+)*?)(?=\n[A-Z][a-z]+\s+[A-Z][a-z]+\s+-|$)'
    
    matches = re.finditer(recommendation_pattern, recommendations_section, re.MULTILINE)
    
    for match in matches:
        recommender_name = match.group(1).strip()
        recommender_title = match.group(2).strip()
        date = match.group(3).strip()
        recommendation_text = match.group(4).strip()
        
        recommendation_entry = {
            "recommender_name": recommender_name,
            "recommender_title": recommender_title,
            "date": date,
            "text": recommendation_text
        }
        
        profile_data["recommendations"].append(recommendation_entry)


def _parse_interests(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract interests (companies, groups, causes)"""
    interests_section = _extract_section(text, "Interests", ["Experience", "Education", "Skills", "Recommendations"])
    
    if not interests_section:
        return
    
    # Companies
    companies_section = _extract_section(interests_section, "Companies", ["Groups", "Causes"])
    if companies_section:
        # Extract company names (usually capitalized, may have follower counts)
        company_pattern = r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*(?:\s+Inc\.|LLC|Corp\.)?)'
        matches = re.finditer(company_pattern, companies_section)
        for match in matches:
            company = match.group(1).strip()
            if len(company) > 2 and company not in profile_data["interests"]["companies"]:
                profile_data["interests"]["companies"].append(company)
    
    # Groups
    groups_section = _extract_section(interests_section, "Groups", ["Companies", "Causes"])
    if groups_section:
        group_pattern = r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)'
        matches = re.finditer(group_pattern, groups_section)
        for match in matches:
            group = match.group(1).strip()
            if len(group) > 2 and group not in profile_data["interests"]["groups"]:
                profile_data["interests"]["groups"].append(group)
    
    # Causes
    causes_section = _extract_section(interests_section, "Causes", ["Companies", "Groups"])
    if causes_section:
        cause_pattern = r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)'
        matches = re.finditer(cause_pattern, causes_section)
        for match in matches:
            cause = match.group(1).strip()
            if len(cause) > 2 and cause not in profile_data["interests"]["causes"]:
                profile_data["interests"]["causes"].append(cause)


def _parse_certifications(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract certifications"""
    cert_section = _extract_section(text, "Certifications", ["Experience", "Education", "Skills"])
    
    if not cert_section:
        return
    
    # Pattern: Certification Name, Issuing Organization, Date
    cert_pattern = r'([^\n]+?),\s+([^\n]+?),\s+([A-Z][a-z]+\s+\d{4}|\d{4})'
    
    matches = re.finditer(cert_pattern, cert_section)
    
    for match in matches:
        cert_entry = {
            "name": match.group(1).strip(),
            "issuing_organization": match.group(2).strip(),
            "date": match.group(3).strip()
        }
        profile_data["certifications"].append(cert_entry)


def _parse_languages(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract languages"""
    languages_section = _extract_section(text, "Languages", ["Experience", "Education", "Skills"])
    
    if not languages_section:
        return
    
    # Common language names
    language_pattern = r'\b(?:English|Spanish|French|German|Italian|Portuguese|Chinese|Japanese|Korean|Arabic|Hindi|Russian|Dutch|Swedish|Norwegian|Danish|Finnish|Polish|Turkish|Greek|Hebrew|Vietnamese|Thai|Indonesian|Malay|Tagalog)\b'
    
    matches = re.finditer(language_pattern, languages_section, re.IGNORECASE)
    
    for match in matches:
        language = match.group(0)
        if language not in profile_data["languages"]:
            profile_data["languages"].append(language)


def _parse_projects(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract projects"""
    projects_section = _extract_section(text, "Projects", ["Experience", "Education", "Skills"])
    
    if not projects_section:
        return
    
    # Projects usually have: Name, Date, Description
    project_pattern = r'([^\n]+?)\s+([A-Z][a-z]+\s+\d{4}|\d{4})\s+([^\n]+(?:\n[^\n]+)*?)(?=\n[A-Z]|$)'
    
    matches = re.finditer(project_pattern, projects_section, re.MULTILINE)
    
    for match in matches:
        project_entry = {
            "name": match.group(1).strip(),
            "date": match.group(2).strip(),
            "description": match.group(3).strip() if match.group(3) else None
        }
        profile_data["projects"].append(project_entry)


def _parse_publications(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract publications"""
    publications_section = _extract_section(text, "Publications", ["Experience", "Education", "Skills"])
    
    if not publications_section:
        return
    
    # Publications usually have: Title, Publisher, Date
    pub_pattern = r'([^\n]+?),\s+([^\n]+?),\s+([A-Z][a-z]+\s+\d{4}|\d{4})'
    
    matches = re.finditer(pub_pattern, publications_section)
    
    for match in matches:
        pub_entry = {
            "title": match.group(1).strip(),
            "publisher": match.group(2).strip(),
            "date": match.group(3).strip()
        }
        profile_data["publications"].append(pub_entry)


def _parse_volunteer_experience(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract volunteer experience"""
    volunteer_section = _extract_section(text, "Volunteer", ["Experience", "Education", "Skills"])
    
    if not volunteer_section:
        return
    
    # Similar to work experience
    volunteer_pattern = r'([^\n]+?)\s+at\s+([^\n]+?)\s+([A-Z][a-z]{2}\s+\d{4}\s+-\s+(?:Present|[A-Z][a-z]{2}\s+\d{4}))'
    
    matches = re.finditer(volunteer_pattern, volunteer_section)
    
    for match in matches:
        volunteer_entry = {
            "role": match.group(1).strip(),
            "organization": match.group(2).strip(),
            "duration": match.group(3).strip()
        }
        profile_data["volunteer_experience"].append(volunteer_entry)


def _parse_courses(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract courses"""
    courses_section = _extract_section(text, "Courses", ["Experience", "Education", "Skills"])
    
    if not courses_section:
        return
    
    # Courses are usually listed, one per line
    lines = courses_section.split('\n')
    for line in lines:
        line = line.strip()
        if line and len(line) > 3:
            profile_data["courses"].append(line)


def _parse_honors_awards(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract honors and awards"""
    honors_section = _extract_section(text, "Honors", ["Experience", "Education", "Skills", "Awards"])
    
    if not honors_section:
        honors_section = _extract_section(text, "Awards", ["Experience", "Education", "Skills", "Honors"])
    
    if not honors_section:
        return
    
    # Honors/Awards usually have: Name, Issuer, Date
    honor_pattern = r'([^\n]+?)(?:,\s+([^\n]+?))?(?:,\s+([A-Z][a-z]+\s+\d{4}|\d{4}))?'
    
    matches = re.finditer(honor_pattern, honors_section)
    
    for match in matches:
        honor_entry = {
            "name": match.group(1).strip(),
            "issuer": match.group(2).strip() if match.group(2) else None,
            "date": match.group(3).strip() if match.group(3) else None
        }
        profile_data["honors_awards"].append(honor_entry)


def _parse_organizations(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract organizations"""
    orgs_section = _extract_section(text, "Organizations", ["Experience", "Education", "Skills"])
    
    if not orgs_section:
        return
    
    # Organizations are usually listed
    lines = orgs_section.split('\n')
    for line in lines:
        line = line.strip()
        if line and len(line) > 3:
            profile_data["organizations"].append(line)


def _parse_patents(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract patents"""
    patents_section = _extract_section(text, "Patents", ["Experience", "Education", "Skills"])
    
    if not patents_section:
        return
    
    # Patents usually have: Title, Patent Number, Date
    patent_pattern = r'([^\n]+?),\s+(?:Patent\s+)?([A-Z]{2}\d+),\s+([A-Z][a-z]+\s+\d{4}|\d{4})'
    
    matches = re.finditer(patent_pattern, patents_section, re.IGNORECASE)
    
    for match in matches:
        patent_entry = {
            "title": match.group(1).strip(),
            "patent_number": match.group(2).strip(),
            "date": match.group(3).strip()
        }
        profile_data["patents"].append(patent_entry)


def _parse_test_scores(text: str, profile_data: Dict[str, Any]) -> None:
    """Extract test scores"""
    test_section = _extract_section(text, "Test Scores", ["Experience", "Education", "Skills"])
    
    if not test_section:
        return
    
    # Test scores usually have: Test Name, Score, Date
    test_pattern = r'([^\n]+?),\s+(\d+)(?:/\d+)?,\s+([A-Z][a-z]+\s+\d{4}|\d{4})'
    
    matches = re.finditer(test_pattern, test_section)
    
    for match in matches:
        test_entry = {
            "test_name": match.group(1).strip(),
            "score": match.group(2).strip(),
            "date": match.group(3).strip()
        }
        profile_data["test_scores"].append(test_entry)


def _extract_section(text: str, section_name: str, stop_sections: List[str]) -> Optional[str]:
    """
    Extract a section from text between section_name and the next major section.
    
    Args:
        text: Full text to search
        section_name: Name of section to extract
        stop_sections: List of section names that mark the end
        
    Returns:
        Extracted section text or None if not found
    """
    # Find the section header
    section_pattern = rf'^#?\s*{re.escape(section_name)}\s*$'
    match = re.search(section_pattern, text, re.MULTILINE | re.IGNORECASE)
    
    if not match:
        return None
    
    start_pos = match.end()
    
    # Find the next major section
    end_pos = len(text)
    for stop_section in stop_sections:
        stop_pattern = rf'^#?\s*{re.escape(stop_section)}\s*$'
        stop_match = re.search(stop_pattern, text[start_pos:], re.MULTILINE | re.IGNORECASE)
        if stop_match and stop_match.start() < (end_pos - start_pos):
            end_pos = start_pos + stop_match.start()
    
    return text[start_pos:end_pos].strip()


def save_profile_json(profile_data: Dict[str, Any], output_path: str) -> None:
    """
    Save parsed profile data to a JSON file.
    
    Args:
        profile_data: Parsed profile data dictionary
        output_path: Path where JSON should be saved
    """
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(profile_data, f, indent=2, ensure_ascii=False)

