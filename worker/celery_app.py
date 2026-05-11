from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "freeapi",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "worker.health_check",
        "worker.scanner_worker",
        "worker.audit_worker",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_soft_time_limit=300,
    task_time_limit=360,
)

celery_app.conf.beat_schedule = {
    "check-all-providers-health": {
        "task": "worker.health_check.run_all_health_checks",
        "schedule": settings.health_check_interval_minutes * 60,
    },
    "recompute-all-reputations": {
        "task": "worker.health_check.update_reputation_scores",
        "schedule": 3600,
    },
}
