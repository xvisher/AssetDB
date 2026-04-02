# Import all models here so Alembic can discover them via metadata
from app.models.asset import Asset  # noqa: F401
from app.models.asset_type import AssetTypeDefinition  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.connector_config import ConnectorConfig  # noqa: F401
from app.models.sync_job import SyncJob  # noqa: F401
from app.models.tenant import Tenant  # noqa: F401
from app.models.user import User  # noqa: F401
