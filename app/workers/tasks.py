"""
Celery tasks for AssetDB background workers.
"""
from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from uuid import UUID

from app.workers.celery_app import celery_app


@celery_app.task(name="purge_expired_audit_logs")
def purge_expired_audit_logs() -> dict:
    """
    Nightly maintenance: delete audit_log rows older than each tenant's
    plan_audit_retention_days limit.

    Free = 30 days, Starter = 90 days, Professional = 365 days, Enterprise = 7 years.
    """
    return asyncio.run(_async_purge_audit_logs())


async def _async_purge_audit_logs() -> dict:
    from datetime import timedelta

    from sqlalchemy import delete, select

    from app.db.session import AsyncSessionLocal
    from app.models.audit_log import AuditLog
    from app.models.tenant import Tenant

    total_deleted = 0
    async with AsyncSessionLocal() as db:
        tenants_result = await db.execute(
            select(Tenant.id, Tenant.plan_audit_retention_days)
        )
        for tenant_id, retention_days in tenants_result:
            cutoff = datetime.now(UTC) - timedelta(days=retention_days)
            result = await db.execute(
                delete(AuditLog).where(
                    AuditLog.tenant_id == tenant_id,
                    AuditLog.created_at < cutoff,
                )
            )
            total_deleted += result.rowcount
        await db.commit()

    return {"deleted": total_deleted}


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60, name="sync_connector")
def sync_connector_task(self, tenant_id: str, connector_type: str, job_id: str) -> dict:
    """
    Run a full connector sync:
      1. Load ConnectorConfig + decrypt credentials
      2. Instantiate connector via registry
      3. Execute connector.sync(db)
      4. Update SyncJob record with result
    """
    return asyncio.run(_async_sync(self, tenant_id, connector_type, job_id))


async def _async_sync(task, tenant_id: str, connector_type: str, job_id: str) -> dict:
    from sqlalchemy import select

    from app.connectors.registry import get_connector
    from app.core.security import decrypt_credentials
    from app.db.session import AsyncSessionLocal
    from app.models.connector_config import ConnectorConfig
    from app.models.sync_job import SyncJob

    async with AsyncSessionLocal() as db:
        # Load SyncJob
        job_result = await db.execute(select(SyncJob).where(SyncJob.id == UUID(job_id)))
        job = job_result.scalar_one_or_none()
        if not job:
            return {"error": f"SyncJob {job_id} not found"}

        job.status = "running"
        job.started_at = datetime.now(UTC)
        await db.commit()

        try:
            # Load ConnectorConfig
            config_result = await db.execute(
                select(ConnectorConfig).where(
                    ConnectorConfig.tenant_id == UUID(tenant_id),
                    ConnectorConfig.connector_type == connector_type,
                )
            )
            config = config_result.scalar_one_or_none()
            if not config:
                raise ValueError(f"ConnectorConfig not found for {connector_type}")

            credentials = json.loads(decrypt_credentials(config.credentials_enc))
            connector_cls = get_connector(connector_type)
            connector = connector_cls(tenant_id=UUID(tenant_id), config=credentials)

            result = await connector.sync(db)

            job.status = "success"
            job.assets_created = result.created
            job.assets_updated = result.updated
            job.assets_failed = result.failed
            job.finished_at = datetime.now(UTC)

            from sqlalchemy import func
            config.last_sync_at = datetime.now(UTC)
            await db.commit()

            return result.to_dict()

        except Exception as exc:
            job.status = "failed"
            job.error_detail = str(exc)
            job.finished_at = datetime.now(UTC)
            await db.commit()

            try:
                raise task.retry(exc=exc, countdown=2 ** task.request.retries * 60)
            except task.MaxRetriesExceededError:
                return {"error": str(exc)}
