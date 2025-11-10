# app/tasks.py (replace relevant parts)
from .celery_app import celery
from .extractor import pdf_to_text_bytes
from .parser import parse_resume
from .scorer import compute_score
from .config import Config
import base64
import logging

logger = logging.getLogger(__name__)

@celery.task(bind=True)
def process_resume_task(self, pdf_b64: str, job_description: str = "", required_skills: list = None, domain: str = None, weights: dict = None):
    """
    pdf_b64: base64-encoded PDF bytes (safe for JSON transport)
    Returns dict: {score, breakdown, extracted, notes}
    """
    try:
        pdf_bytes = base64.b64decode(pdf_b64)

        # 1) extract text (OCR fallback enabled)
        text, ocr_used = pdf_to_text_bytes(pdf_bytes, use_ocr_fallback=True)

        if not text or len(text.strip()) < 30:
            return {"error": "could not extract text from PDF", "status": "failed"}

        # 2) parse resume
        parsed = parse_resume(text, job_description=job_description, required_skills=required_skills)

        # 3) compute score (read expected years + required degrees from config)
        expected_years = getattr(Config, "EXPECTED_EXPERIENCE_YEARS", 5)
        required_degrees = getattr(Config, "REQUIRED_EDUCATION_KEYWORDS", ["mbbs", "md", "ms"])

        score, breakdown = compute_score(
            parsed,
            job_description=job_description,
            required_skills=required_skills,
            expected_years=expected_years,
            required_education_keywords=required_degrees,
            weights=weights,
            domain=domain
        )

        result = {
            "score": score,
            "breakdown": breakdown,
            "extracted": parsed,
            "notes": "OCR used" if ocr_used else "text_extracted",
            "status": "completed"
        }
        return result

    except Exception as e:
        logger.exception("Task failed: %s", e)
        return {"error": str(e), "status": "failed"}
