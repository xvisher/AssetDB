from fastapi import APIRouter

from app.api.v1 import assets, asset_types, auth, billing, connectors, sync_jobs, audit_log, users

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(assets.router, prefix="/assets", tags=["assets"])
api_router.include_router(asset_types.router, prefix="/asset-types", tags=["asset-types"])
api_router.include_router(connectors.router, prefix="/connectors", tags=["connectors"])
api_router.include_router(sync_jobs.router, prefix="/sync-jobs", tags=["sync-jobs"])
api_router.include_router(audit_log.router, prefix="/audit-log", tags=["audit-log"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(billing.router, prefix="/billing", tags=["billing"])
