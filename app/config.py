import os
from dotenv import load_dotenv
load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'change_this')
    MAX_UPLOAD_MB = int(os.getenv('MAX_UPLOAD_MB', 10))
    EXPECTED_EXPERIENCE_YEARS = int(os.getenv('EXPECTED_EXPERIENCE_YEARS', 5))

    # optional: comma-separated education keywords for scoring (e.g. "mbbs,md,ms")
    REQUIRED_EDUCATION_KEYWORDS = [k.strip().lower() for k in (os.getenv('REQUIRED_EDUCATION_KEYWORDS', 'mbbs,md,ms')).split(',') if k.strip()]
