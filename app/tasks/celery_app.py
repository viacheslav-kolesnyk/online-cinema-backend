import os
from celery import Celery
from app.config import settings


# Initialize Celery app instance using the configured Redis URL broker
celery_app = Celery(
    "cinema_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.worker"]
)

# Production optimization parameters
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    worker_max_tasks_per_child=1000,  # Prevents memory leaks by restarting workers periodically
    broker_connection_retry_on_startup=True
)

# Configure the Celery-Beat scheduler timetable layout
celery_app.conf.beat_schedule = {
    "purge-expired-activation-tokens-hourly": {
        "task": "app.tasks.worker.purge_expired_tokens_task",
        "schedule": 3600.0,  # Runs exactly every 60 minutes (3600 seconds)
    },
}
