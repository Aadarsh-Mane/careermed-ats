# app/scorer.py
from typing import Dict, List, Tuple, Optional
import math

try:
    from thefuzz import fuzz
    FUZZ_AVAILABLE = True
except Exception:
    FUZZ_AVAILABLE = False

# Default base weights (kept as fallback)
DEFAULT_WEIGHTS = {
    "skills": 40,
    "experience": 30,
    "education": 10,
    "format_quality": 10,
    "keywords": 10
}

# Domain-specific weight profiles (you can extend)
DOMAIN_PROFILES = {
    "medical": {
        "skills": 45,
        "experience": 30,
        "education": 15,
        "format_quality": 5,
        "keywords": 5
    },
    "tech": {
        "skills": 40,
        "experience": 25,
        "education": 5,
        "format_quality": 10,
        "keywords": 20
    },
    "default": DEFAULT_WEIGHTS
}

def _merge_weights(defaults: Dict[str, int], override: Optional[Dict[str, int]]) -> Dict[str, int]:
    if not override:
        return defaults.copy()
    w = defaults.copy()
    for k, v in override.items():
        if k in w and isinstance(v, (int, float)):
            w[k] = int(v)
    return w

def _fuzzy_match(a: str, b: str) -> int:
    if FUZZ_AVAILABLE:
        try:
            return fuzz.partial_ratio(a.lower(), b.lower())
        except Exception:
            pass
    return 100 if a.lower() in b.lower() else 0

def _skill_score(resume_skills: List[str], required_skills: List[str], weight: int) -> int:
    if not required_skills:
        return round(weight * min(len(resume_skills) / 10.0, 1.0))
    matched = 0
    for req in required_skills:
        for rs in resume_skills:
            score = _fuzzy_match(req, rs)
            if score >= 70:
                matched += 1
                break
        else:
            for rs in resume_skills:
                if req.lower() in rs.lower():
                    matched += 1
                    break
    ratio = min(matched / max(len(required_skills), 1), 1.0)
    return round(weight * ratio)

def _experience_score(actual_years: float, expected_years: float, weight: int) -> int:
    if expected_years <= 0:
        return round(weight * min(actual_years / 5.0, 1.0))
    ratio = min(actual_years / expected_years, 1.0)
    return round(weight * ratio)

def _education_score(education_list: List[str], required_degree_keywords: List[str], weight: int) -> int:
    if not required_degree_keywords:
        return round(weight * (1.0 if education_list else 0.4))
    found = 0
    for req in required_degree_keywords:
        for e in education_list:
            if req.lower() in e.lower():
                found = 1
                break
        if found:
            break
    return weight if found else round(weight * 0.4)

def _format_score(text: str, weight: int) -> int:
    score = 0.0
    if len(text) < 200:
        score += 0.3
    else:
        score += 0.9
    headings = ["experience", "education", "skills", "certifications", "projects", "summary"]
    hits = sum(1 for h in headings if h in text.lower())
    score += min(hits / len(headings), 1.0) * 0.9
    score = min(score / 1.8, 1.0)
    return round(weight * score)

def _keyword_score(text: str, job_description: str, weight: int) -> int:
    if not job_description or not text:
        return round(weight * 0.2)
    j_tokens = set([w.lower() for w in job_description.split() if len(w) > 3])
    txt_lower = text.lower()
    matches = sum(1 for t in j_tokens if t in txt_lower)
    ratio = min(matches / max(len(j_tokens), 1), 1.0)
    return round(weight * ratio)

def compute_score(parsed: Dict,
                  job_description: str = "",
                  required_skills: List[str] = None,
                  expected_years: float = 5.0,
                  required_education_keywords: List[str] = None,
                  weights: Dict[str, int] = None,
                  domain: Optional[str] = None) -> Tuple[int, Dict]:
    """
    parsed: output of parse_resume()
    weights: optional dict to override scoring weights, e.g. {'skills':50, 'experience':20, ...}
    domain: optional string like 'medical' or 'tech' - selects a default profile which is then overridden by weights param
    """
    # Resolve base profile
    profile = DOMAIN_PROFILES.get(domain.lower(), DOMAIN_PROFILES["default"]) if domain else DOMAIN_PROFILES["default"]
    merged = _merge_weights(profile, weights)

    resume_skills = parsed.get("skills", [])
    education_list = parsed.get("education", [])
    text_snippet = " ".join(parsed.get("highlights", [])) + " " + " ".join(education_list)

    skill_pts = _skill_score(resume_skills, required_skills or [], merged["skills"])
    exp_pts = _experience_score(parsed.get("total_relevant_experience_years", 0.0), expected_years, merged["experience"])
    edu_pts = _education_score(education_list, required_education_keywords or [], merged["education"])
    fmt_pts = _format_score(text_snippet, merged["format_quality"])
    kw_pts = _keyword_score(" ".join(parsed.get("highlights", [])) + " " + text_snippet, job_description, merged["keywords"])

    total = skill_pts + exp_pts + edu_pts + fmt_pts + kw_pts
    total = int(max(0, min(100, total)))  # clamp

    breakdown = {
        "skills": skill_pts,
        "experience": exp_pts,
        "education": edu_pts,
        "format_quality": fmt_pts,
        "keywords": kw_pts,
        "weights_used": merged
    }
    return total, breakdown

# Quick test guard (unchanged behavior if run directly)
if __name__ == "__main__":
    sample_parsed = {
        "skills": ["ICU management", "EMR", "ACLS"],
        "total_relevant_experience_years": 4,
        "education": ["MBBS - AIIMS 2012-2017"],
        "highlights": ["4 years ICU experience at Apollo"]
    }
    score, breakdown = compute_score(
        sample_parsed,
        job_description="ICU doctor with ACLS and EMR",
        required_skills=["ICU", "EMR", "ACLS"],
        expected_years=3,
        required_education_keywords=["mbbs"],
        domain="medical"
    )
    print("Score:", score)
    print("Breakdown:", breakdown)
