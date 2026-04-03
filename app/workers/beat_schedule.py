"""
Celery Beat periodic task schedule.

In production, sync intervals should be read dynamically from
connector_configs.settings['sync_interval_minutes'] and loaded at startup.
This file provides sensible defaults for development.
"""
from celery.schedules import crontab

from app.workers.celery_app import celery_app

# Example: run a full sync for all enabled connectors every hour
# In production, replace with a dynamic scheduler that reads from DB.
celery_app.conf.beat_schedule = {
    # Placeholder — production should dynamically build these from DB
    "example-hourly-sync": {
        "task": "sync_connector",
        "schedule": crontab(minute=0),  # top of every hour
        "args": [],                     # tenant_id + connector_type filled dynamically
    },
    # Enforce audit log retention limits for all tenants nightly at 2am UTC
    "purge-expired-audit-logs": {
        "task": "purge_expired_audit_logs",
        "schedule": crontab(hour=2, minute=0),
    },
}
