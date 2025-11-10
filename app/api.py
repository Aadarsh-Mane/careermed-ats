# app/api.py
from flask import Blueprint, request, jsonify, current_app
from .extractor import pdf_to_text_bytes
from .parser import parse_resume
from .scorer import compute_score
from .config import Config
import io

bp = Blueprint('api', __name__)

@bp.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'}), 200

@bp.route('/score', methods=['POST'])
def score():
    """
    Single simplified endpoint:
    - Always uses OCR fallback (more robust for scanned or varied PDFs)
    - Returns compact JSON with:
        { score: int, breakdown: {...}, features: {skills, education, experience_years, certifications, name, email, phone, highlights} }
    """
    if 'resume' not in request.files:
        return jsonify({'error': "Missing file field 'resume'"}), 400

    file = request.files['resume']
    if file.filename.strip() == '':
        return jsonify({'error': 'Empty filename'}), 400

    # size guard
    max_mb = current_app.config.get('MAX_UPLOAD_MB', 20)
    file.stream.seek(0, 2)
    size_bytes = file.stream.tell()
    file.stream.seek(0)
    if size_bytes > max_mb * 1024 * 1024:
        return jsonify({'error': f'File exceeds {max_mb} MB limit'}), 400

    pdf_bytes = file.read()

    # Use OCR fallback to avoid separate async flow — simpler for your use case
    text, ocr_used = pdf_to_text_bytes(pdf_bytes, use_ocr_fallback=True)

    if not text or len(text.strip()) < 20:
        return jsonify({'error': 'Could not extract readable text from PDF'}), 400

    # optional client-provided job_description / required_skills (for better scoring)
    job_description = request.form.get('job_description', '')
    required_skills = request.form.getlist('required_skills')

    # parse and score
    parsed = parse_resume(text, job_description=job_description, required_skills=required_skills)

    # read expected years and required education keywords from Config
    expected_years = getattr(Config, "EXPECTED_EXPERIENCE_YEARS", 5)
    required_degrees = getattr(Config, "REQUIRED_EDUCATION_KEYWORDS", ["mbbs", "md", "ms"])

    score_val, breakdown = compute_score(
        parsed,
        job_description=job_description,
        required_skills=required_skills,
        expected_years=expected_years,
        required_education_keywords=required_degrees
    )

    # minimal features for filtering/shortlisting
    features = {
        "name": parsed.get("name"),
        "email": parsed.get("email"),
        "phone": parsed.get("phone"),
        "skills": parsed.get("skills", []),
        "education": parsed.get("education", []),
        "experience_years": parsed.get("total_relevant_experience_years", 0.0),
        "certifications": parsed.get("certifications", []),
        "highlights": parsed.get("highlights", [])
    }

    resp = {
        "score": score_val,
        "breakdown": breakdown,
        "features": features,
        "notes": "ocr_used" if ocr_used else "text_extracted"
    }
    return jsonify(resp), 200
