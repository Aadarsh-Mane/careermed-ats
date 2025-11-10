# app/celery_app.py
from celery import Celery
import os
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery = Celery(
    "carrearmed_ats",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

# Optional: tune serialization & time limits
celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_time_limit=300,   # seconds
    task_soft_time_limit=240,
)
