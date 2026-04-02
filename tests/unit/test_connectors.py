"""Unit tests for connector normalization (no network/DB required)."""
import os
import pytest
from uuid import uuid4

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("ENCRYPTION_KEY", "test-enc-key-32bytes-unit-tests!")

from app.connectors.base import RawAsset
from app.connectors.abm.connector import ABMConnector
from app.connectors.mdm.jamf import JamfConnector
from app.connectors.mdm.intune import IntuneConnector
from app.connectors.registry import get_connector, list_connectors


def test_registry_contains_expected_connectors():
    connectors = list_connectors()
    assert "abm" in connectors
    assert "jira" in connectors
    assert "jamf" in connectors
    assert "intune" in connectors


def test_registry_get_connector():
    cls = get_connector("abm")
    assert cls is ABMConnector


def test_registry_unknown_connector_raises():
    with pytest.raises(ValueError, match="Unknown connector type"):
        get_connector("nonexistent")


def test_abm_normalize_macbook():
    connector = ABMConnector(tenant_id=uuid4(), config={})
    raw = RawAsset(
        external_id="DEV001",
        raw_data={
            "serial_number": "C02XTEST1234",
            "device_id": "DEV001",
            "model": "MacBook Pro",
            "description": "MacBook Pro (16-inch, 2023)",
            "color": "Space Gray",
            "os": "macOS 14.0",
            "device_family": "Mac",
            "profile_status": "pushed",
        },
    )
    upsert = connector.normalize(raw)
    assert upsert.serial_number == "C02XTEST1234"
    assert upsert.asset_type == "macbook_pro"
    assert upsert.source == "abm"
    assert upsert.attributes["enrollment_status"] == "enrolled"
    assert upsert.attributes["model"] == "MacBook Pro"


def test_abm_normalize_iphone():
    connector = ABMConnector(tenant_id=uuid4(), config={})
    raw = RawAsset(
        external_id="DEV002",
        raw_data={
            "serial_number": "DNXTEST5678",
            "device_id": "DEV002",
            "model": "iPhone 15 Pro",
            "device_family": "iPhone",
            "profile_status": "empty",
        },
    )
    upsert = connector.normalize(raw)
    assert upsert.asset_type == "iphone"
    assert upsert.attributes["enrollment_status"] == "pending"


def test_jamf_normalize_macbook():
    connector = JamfConnector(tenant_id=uuid4(), config={})
    raw = RawAsset(
        external_id="42",
        raw_data={
            "serialNumber": "C02JTEST9999",
            "hardware": {
                "model": "MacBook Pro (14-inch, 2023)",
                "modelIdentifier": "MacBookPro18,1",
                "processorType": "Apple M2 Pro",
                "totalRamMegabytes": 16384,
                "diskCapacityMegabytes": 512000,
            },
            "operatingSystem": {"version": "14.1", "build": "23B74"},
            "lastContactTime": "2026-04-01T10:00:00Z",
            "managed": True,
            "supervised": True,
        },
    )
    upsert = connector.normalize(raw)
    assert upsert.serial_number == "C02JTEST9999"
    assert upsert.asset_type == "macbook_pro"
    assert upsert.source == "jamf"
    assert upsert.attributes["os_version"] == "14.1"


def test_intune_normalize_mac():
    connector = IntuneConnector(tenant_id=uuid4(), config={})
    raw = RawAsset(
        external_id="intune-id-001",
        raw_data={
            "id": "intune-id-001",
            "serialNumber": "C02INTEST001",
            "operatingSystem": "macOS",
            "osVersion": "14.1",
            "model": "MacBook Air",
            "manufacturer": "Apple",
            "complianceState": "compliant",
            "deviceEnrollmentType": "userEnrollment",
            "lastSyncDateTime": "2026-04-01T09:00:00Z",
            "managedDeviceName": "Johns-MacBook-Air",
            "azureADDeviceId": "azure-id-001",
        },
    )
    upsert = connector.normalize(raw)
    assert upsert.serial_number == "C02INTEST001"
    assert upsert.asset_type == "mac"
    assert upsert.source == "intune"
    assert upsert.attributes["compliance_state"] == "compliant"
