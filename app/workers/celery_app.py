from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "assetdb",
    broker=str(settings.REDIS_URL),
    backend=str(settings.REDIS_URL),
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # Retry policy defaults — individual tasks can override
    task_default_retry_delay=60,
    task_max_retries=3,
)
