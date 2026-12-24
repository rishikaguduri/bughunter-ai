from celery import Celery

from .config import settings
from .workflow import run_scan, verify_proposal

celery = Celery("bughunter", broker=settings.redis_url, backend=settings.redis_url)
celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_time_limit=240,
    task_soft_time_limit=220,
    worker_prefetch_multiplier=1,
    result_expires=3600,
)
scan_task = celery.task(name="bughunter.run_scan")(run_scan)
verify_task = celery.task(name="bughunter.verify_proposal")(verify_proposal)
