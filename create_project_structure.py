import os
from pathlib import Path

# ---------- CONFIGURATION ----------
project_name = "carrearmed-ats"
base_dir = Path.cwd() / project_name

# Folders to create
folders = [
    "app",
    "app/modules",
    "tests",
    "sample_resumes"
]

# Files to create (with their default content)
files = {
    ".env": "FLASK_ENV=development\nSECRET_KEY=change_this\nMAX_UPLOAD_MB=10\nEXPECTED_EXPERIENCE_YEARS=5\n",
    "requirements.txt": "Flask==3.1.2\npdfplumber==0.8.0\npytesseract==0.3.13\npdf2image==1.16.3\nthefuzz==0.22.1\npython-dotenv==1.0.0\ngunicorn==20.1.0\n",
    "README.md": "# Carrearmed ATS Project\n\nAI-powered Resume Scoring System for Medical Jobs.\n",
    ".gitignore": "__pycache__/\n*.pyc\n.env\nvenv/\n*.pdf\n",
    "run.py": (
        "from app import create_app\n\n"
        "app = create_app()\n\n"
        "if __name__ == '__main__':\n"
        "    app.run(host='0.0.0.0', port=8000, debug=True)\n"
    ),
    "app/__init__.py": (
        "from flask import Flask\n"
        "from .config import Config\n\n"
        "def create_app():\n"
        "    app = Flask(__name__)\n"
        "    app.config.from_object(Config)\n"
        "    from .api import bp as api_bp\n"
        "    app.register_blueprint(api_bp, url_prefix='/')\n"
        "    return app\n"
    ),
    "app/api.py": (
        "from flask import Blueprint, request, jsonify, current_app\n"
        "from .extractor import pdf_to_text_bytes\n\n"
        "bp = Blueprint('api', __name__)\n\n"
        "@bp.route('/health', methods=['GET'])\n"
        "def health():\n"
        "    return jsonify({'status': 'ok'}), 200\n\n"
        "@bp.route('/score', methods=['POST'])\n"
        "def score():\n"
        "    if 'resume' not in request.files:\n"
        "        return jsonify({'error': 'resume file missing'}), 400\n"
        "    file = request.files['resume']\n"
        "    if file.filename == '':\n"
        "        return jsonify({'error': 'empty filename'}), 400\n\n"
        "    pdf_bytes = file.read()\n"
        "    text, ocr_used = pdf_to_text_bytes(pdf_bytes)\n"
        "    if not text:\n"
        "        return jsonify({'error': 'could not extract text'}), 400\n\n"
        "    return jsonify({\n"
        "        'score': None,\n"
        "        'breakdown': {},\n"
        "        'extracted': {'raw_text_snippet': text[:500]},\n"
        "        'notes': 'ocr_used' if ocr_used else 'text_extracted'\n"
        "    }), 200\n"
    ),
    "app/config.py": (
        "import os\n"
        "from dotenv import load_dotenv\n"
        "load_dotenv()\n\n"
        "class Config:\n"
        "    SECRET_KEY = os.getenv('SECRET_KEY', 'change_this')\n"
        "    MAX_UPLOAD_MB = int(os.getenv('MAX_UPLOAD_MB', 10))\n"
        "    EXPECTED_EXPERIENCE_YEARS = int(os.getenv('EXPECTED_EXPERIENCE_YEARS', 5))\n"
    ),
    "app/extractor.py": (
        "import io\n"
        "import pdfplumber\n\n"
        "def pdf_to_text_bytes(pdf_bytes: bytes):\n"
        "    text = ''\n"
        "    try:\n"
        "        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:\n"
        "            for page in pdf.pages:\n"
        "                page_text = page.extract_text()\n"
        "                if page_text:\n"
        "                    text += '\\n' + page_text\n"
        "    except Exception as e:\n"
        "        text = ''\n"
        "    return text.strip(), False\n"
    ),
    "tests/__init__.py": "",
    "tests/test_extractor.py": "# Tests for PDF extraction will go here.\n",
    "tests/test_parser.py": "# Tests for parser will go here.\n",
    "tests/test_scorer.py": "# Tests for scoring will go here.\n",
}

# ---------- CREATION LOGIC ----------
def create_structure():
    print(f"🚀 Creating project structure for '{project_name}'...\n")

    # Create base directory
    os.makedirs(base_dir, exist_ok=True)

    # Create folders
    for folder in folders:
        path = base_dir / folder
        path.mkdir(parents=True, exist_ok=True)
        print(f"📁 Created folder: {path}")

    # Create files with content
    for relative_path, content in files.items():
        file_path = base_dir / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"📄 Created file: {file_path}")

    print("\n✅ Project structure created successfully!")

# ---------- RUN ----------
if __name__ == "__main__":
    create_structure()
