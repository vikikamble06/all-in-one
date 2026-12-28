"""Celery application configuration for production background workers with Redis."""

from app.config import get_settings

settings = get_settings()

celery_app = None
if settings.use_celery:
    from celery import Celery

    celery_app = Celery(
        "pdf_master_pro",
        broker=settings.redis_url,
        backend=settings.redis_url,
        include=["app.jobs"],
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_track_started=True,
        task_time_limit=settings.job_timeout_seconds,
        task_soft_time_limit=max(30, settings.job_timeout_seconds - 15),
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
        beat_schedule={
            "cleanup-expired-jobs": {
                "task": "app.jobs.cleanup_expired_jobs_task",
                "schedule": settings.cleanup_interval_minutes * 60.0,
            }
        },
    )

