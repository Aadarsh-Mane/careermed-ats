# app/parser.py
"""
Parser for resume text -> structured fields.

Functions:
- extract_contact(text)
- extract_name(text)
- extract_skills(text, required_skills=None, global_skill_list=None)
- extract_experience_years(text)
- extract_education(text)
- extract_certifications(text)
- extract_highlights(text, n=5, job_description=None)

Design goals:
- Simple, deterministic heuristics + regex
- Defensive: always return consistent types (dicts, lists, floats)
"""

import re
from collections import Counter
from datetime import datetime
from typing import List, Tuple, Dict, Optional

# Regex patterns
EMAIL_RE = re.compile(r"[a-zA-Z0-9+._%\-]+@[a-zA-Z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-\.]?)?(?:\(?\d{2,4}\)?[\s\-\.]?)?\d{6,10}")
YEAR_RANGE_RE = re.compile(r"(\b(?:19|20)\d{2}\b)\s*[-–]\s*(\b(?:19|20)\d{2}\b)")
# More permissive month-year range regex: matches "Jan 2021 - Mar 2022", "Jan,2021 - Mar,2022", "January 2021 - 2022"
MONTH_YEAR_RANGE_RE = re.compile(
    r"([A-Za-z]{3,9}\.?\s*,?\s*\d{4})\s*[-–to]+\s*([A-Za-z]{3,9}\.?\s*,?\s*\d{2,4}|\d{4})",
    flags=re.IGNORECASE,
)
YEARS_WORD_RE = re.compile(r"(\d+(\.\d+)?)\s+(?:years|yrs)\b", flags=re.IGNORECASE)

# Small curated lists for medical domain (starter)
DEFAULT_SKILLS = [
    "internal medicine", "icu", "emergency", "emr", "patient management",
    "clinical documentation", "acls", "bls", "ventilator", "anesthesia",
    "surgery", "cardiology", "pediatrics", "radiology", "oncology"
]

EDUCATION_KEYWORDS = [
    "mbbs", "md", "ms", "diploma", "dm", "mbbs.", "md.", "bachelor", "master", "phd", "b.e", "b.e.", "btech", "b.tech", "bsc"
]

CERT_KEYWORDS = [
    "acls", "bls", "advanced cardiac life support", "basic life support",
    "bcls", "heartsaver", "usmle", "pgcert", "certified"
]

SENTENCE_SPLIT_RE = re.compile(r'(?<=[\.\?\!])\s+')

# ---------------- Helpers ---------------- #
def _lines(text: str) -> List[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


# ---------------- Extractions ---------------- #
def extract_contact(text: str) -> Dict[str, Optional[str]]:
    """Extract email and phone (first occurrence)."""
    email_m = EMAIL_RE.search(text)
    phone_m = PHONE_RE.search(text)
    email = email_m.group(0) if email_m else None
    phone = phone_m.group(0) if phone_m else None
    # normalize phone: keep digits and leading +
    if phone:
        normalized = re.sub(r"[^\d\+]", "", phone)
        phone = normalized
    return {"email": email, "phone": phone}


def extract_name(text: str) -> Optional[str]:
    """
    Heuristic: look at the top lines (first 12) and find the first line that
    looks like a name: 2-4 words, title case (has capital letters), not keywords.
    """
    keywords = {"curriculum", "objective", "profile", "contact", "email", "phone", "address", "summary"}
    for ln in _lines(text)[:12]:
        words = ln.split()
        if not (2 <= len(words) <= 4):
            continue
        low = ln.lower()
        if any(k in low for k in keywords):
            continue
        # simple check: contains some alphabetic chars and at least one uppercase
        if re.search(r"[A-Za-z]", ln) and re.search(r"[A-Z]", ln):
            # filter out lines with @ or digits-heavy lines
            if "@" in ln or re.search(r"\d", ln):
                continue
            # probable name
            return ln.strip()
    return None


def extract_skills(text: str,
                   required_skills: Optional[List[str]] = None,
                   global_skill_list: Optional[List[str]] = None) -> List[str]:
    """
    Improved skill extractor:
      - finds comma/pipe/slash-separated lists in top lines
      - detects common programming / ML tokens (python, tensorflow, pytorch)
      - extracts uppercase acronyms (ACLS, NLP, ML) and common two-word tokens
      - dedupes and returns sorted list
    """
    lower = text.lower()
    found = set()

    # 1) check explicit required_skills or a provided global skill pool
    pool = required_skills if required_skills else (global_skill_list if global_skill_list else DEFAULT_SKILLS)
    for skill in pool:
        if skill and skill.lower() in lower:
            found.add(skill.strip())

    # 2) scan first 80 lines for skill-ish lists or headings
    lines = _lines(text)[:80]
    for ln in lines:
        ln_lower = ln.lower()
        if any(k in ln_lower for k in ("skills", "programming languages", "tools", "frameworks", "technical", "technologies", "machine learning", "data science")) or (',' in ln and len(ln.split(',')) > 1):
            toks = re.split(r"[,\|/;•\n]", ln)
            for t in toks:
                tok = t.strip()
                if len(tok) >= 2 and re.search(r"[A-Za-z]", tok):
                    if tok.lower() not in {"and", "or", "with", "of", "the"}:
                        found.add(tok)

    # 3) find common single-word tech tokens anywhere
    common_tokens = ["python", "java", "javascript", "tensorflow", "pytorch", "scikit-learn", "scikit", "pandas", "numpy", "sql", "nlp", "cv", "computer vision", "machine learning", "deep learning"]
    for tok in common_tokens:
        if tok in lower:
            # title-case tokens that are purely alphabetic for cosmetic consistency
            found.add(tok.title() if tok.isalpha() else tok)

    # 4) extract uppercase acronyms (2-6 letters)
    for tok in re.findall(r"\b[A-Z]{2,6}\b", text):
        if tok.lower() not in {"cv", "mr", "ms"}:
            found.add(tok)

    # normalize and dedupe
    cleaned = set()
    for s in found:
        s2 = re.sub(r'\s+', ' ', s).strip()
        # remove stray punctuation at ends
        s2 = s2.strip(" -,:;.")
        if s2:
            cleaned.add(s2)

    return sorted(cleaned)


def extract_experience_years(text: str) -> float:
    """
    Tries several strategies, returns total years (float).
    1) Sum any YEAR ranges like "2016-2019" (year difference)
    2) Month-year ranges like "Jan 2015 - Mar 2019" (approximate years)
    3) Fallback: "X years" pattern
    If multiple methods, prefer parsed ranges; otherwise fallback to years-word.
    """
    total_years = 0.0
    used_ranges = False

    # Year-only ranges
    for m in YEAR_RANGE_RE.finditer(text):
        try:
            y1 = int(m.group(1))
            y2 = int(m.group(2))
            diff = max(0, y2 - y1)
            total_years += diff
            used_ranges = True
        except Exception:
            continue

    # Month-year ranges (approximate)
    for m in MONTH_YEAR_RANGE_RE.finditer(text):
        try:
            start_str, end_str = m.group(1), m.group(2)
            # normalize strings like "Jan,2021" -> "Jan 2021"
            start_str = re.sub(r"[,\s]+", " ", start_str).strip()
            end_str = re.sub(r"[,\s]+", " ", end_str).strip()
            parsed_start = None
            parsed_end = None
            # Try parsing start
            for fmt in ("%b %Y", "%B %Y"):
                try:
                    parsed_start = datetime.strptime(start_str, fmt)
                    break
                except Exception:
                    continue
            # If end is a year only like "2022", parse accordingly
            if re.fullmatch(r"\d{4}", end_str):
                parsed_end = datetime(int(end_str), 1, 1)
            else:
                for fmt in ("%b %Y", "%B %Y"):
                    try:
                        parsed_end = datetime.strptime(end_str, fmt)
                        break
                    except Exception:
                        continue
            if parsed_start and parsed_end:
                months = (parsed_end.year - parsed_start.year) * 12 + (parsed_end.month - parsed_start.month)
                if months > 0:
                    total_years += months / 12.0
                    used_ranges = True
        except Exception:
            continue

    if used_ranges:
        return round(total_years, 1)

    # Fallback: "X years"
    m = YEARS_WORD_RE.search(text)
    if m:
        try:
            return float(m.group(1))
        except Exception:
            pass

    return 0.0


def extract_education(text: str) -> List[str]:
    """
    Detect education lines by keywords and common patterns (B.E, B.Tech, BSc, MBBS, etc.)
    Returns deduped list preserving order.
    """
    found = []
    for ln in _lines(text):
        low = ln.lower()
        if any(k in low for k in EDUCATION_KEYWORDS) or 'university' in low or 'institute' in low or 'sgpa' in low or 'college' in low:
            found.append(ln)
            continue
        # catch common degree patterns like "B.E.", "B E", "BTech", "BE", "M.Tech", "MBBS"
        if re.search(r"\b(b\.?e\.?|btech|b\.?tech|bsc|mtech|m\.?s\.?|mbbs|bachelor|master|phd)\b", ln, flags=re.IGNORECASE):
            found.append(ln)
    # dedupe and keep order
    seen = []
    for e in found:
        if e not in seen:
            seen.append(e)
    return seen


def extract_certifications(text: str) -> List[str]:
    """Return certifications found using CERT_KEYWORDS and short-caps patterns."""
    found = set()
    low = text.lower()
    for k in CERT_KEYWORDS:
        if k in low:
            found.add(k.upper())
    # find all-caps short tokens of size 2-6 (ACLS, BLS, ICU)
    for tok in re.findall(r"\b[A-Z]{2,6}\b", text):
        if tok.lower() not in {"cv", "hr", "mr"} and len(tok) >= 2:
            found.add(tok)
    return sorted(found)


def extract_highlights(text: str, n: int = 5, job_description: Optional[str] = None) -> List[str]:
    """
    Return top-n sentences that are likely important:
    - prioritize sentences with many skill/keyword hits and longer sentences.
    - If job_description provided, prefer sentences with overlapping tokens.
    """
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if not sentences:
        return []

    # score sentences by keyword hits
    keywords = set(DEFAULT_SKILLS + EDUCATION_KEYWORDS + CERT_KEYWORDS)
    if job_description:
        keywords.update([w.lower() for w in re.findall(r"\w+", job_description.lower())])

    scores = []
    for s in sentences:
        s_low = s.lower()
        kw_hits = sum(1 for kw in keywords if kw in s_low)
        # length bonus
        score = kw_hits * 2 + min(len(s.split()), 50) / 50.0
        scores.append((score, s))

    scores.sort(reverse=True, key=lambda x: x[0])
    top = [s for _, s in scores[:n]]
    return top


# -------------- Combined function -------------- #
def parse_resume(text: str, job_description: Optional[str] = None,
                 required_skills: Optional[List[str]] = None) -> Dict:
    """High-level parse that returns all extracted fields."""
    contact = extract_contact(text)
    name = extract_name(text)
    skills = extract_skills(text, required_skills=required_skills)
    years = extract_experience_years(text)
    education = extract_education(text)
    certs = extract_certifications(text)
    highlights = extract_highlights(text, n=5, job_description=job_description)

    return {
        "name": name,
        "email": contact.get("email"),
        "phone": contact.get("phone"),
        "skills": skills,
        "total_relevant_experience_years": years,
        "education": education,
        "certifications": certs,
        "highlights": highlights
    }


# If run as script for quick manual test
if __name__ == "__main__":
    sample = """
    Dr. Anil Kumar
    Email: anil.kumar@example.com | Phone: +91 9876543210

    Summary: 4 years experience in ICU and emergency care. Worked at Apollo Hospital (2018-2022).
    Skills: ICU management, Ventilator handling, EMR, ACLS, BLS
    Education: MBBS - All India Institute of Medical Sciences, 2013-2018
    Certifications: ACLS, BLS
    """
    print(parse_resume(sample, job_description="ICU doctor with ACLS"))
