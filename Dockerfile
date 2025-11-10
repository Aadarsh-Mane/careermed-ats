# Dockerfile (place in project root)
FROM python:3.11-slim

# Install system deps for pdf2image and tesseract/poppler if you plan to use OCR in containers
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    poppler-utils \
    tesseract-ocr \
    libjpeg-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

# Create app user and workdir
ENV APP_HOME=/usr/src/app
RUN mkdir -p $APP_HOME
WORKDIR $APP_HOME

# Copy requirements first (Docker layer caching)
COPY requirements.txt .

# Install Python deps
RUN pip install --upgrade pip setuptools wheel
RUN pip install -r requirements.txt

# Copy project
COPY . .

# Ensure app module is discoverable
ENV PYTHONPATH=$APP_HOME

# Expose port for web server
EXPOSE 8000

# Default command is to run gunicorn (used by "web" service)
# The worker service overrides this via docker-compose command.
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:8000", "app:create_app()"]
