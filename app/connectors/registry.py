"""
Connector registry — maps connector_type strings to connector classes.

Usage:
    @register_connector
    class MyConnector(BaseConnector):
        connector_type = "my_system"

    cls = get_connector("my_system")
    instance = cls(tenant_id=..., config=...)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.connectors.base import BaseConnector

_registry: dict[str, type["BaseConnector"]] = {}


def register_connector(cls: type["BaseConnector"]) -> type["BaseConnector"]:
    """Class decorator that registers a connector by its connector_type."""
    _registry[cls.connector_type] = cls
    return cls


def get_connector(connector_type: str) -> type["BaseConnector"]:
    if connector_type not in _registry:
        raise ValueError(
            f"Unknown connector type: '{connector_type}'. "
            f"Available: {list(_registry.keys())}"
        )
    return _registry[connector_type]


def list_connectors() -> list[str]:
    return list(_registry.keys())
