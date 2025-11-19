from celery import Celery
from app.config import settings

celery_app = Celery(
    "app",
    broker=settings.REDIS_BROKER_URL,  # e.g., "redis://localhost:6379/0"
    backend=settings.REDIS_BACKEND_URL  # e.g., "redis://localhost:6379/1"
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)
