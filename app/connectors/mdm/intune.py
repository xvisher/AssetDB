"""
Microsoft Intune Connector (via Microsoft Graph API)

Fetches managed device inventory, compliance state, and OS details.

Auth: Azure AD OAuth2 client credentials (MSAL)
API:  https://graph.microsoft.com/v1.0/deviceManagement/managedDevices
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

import httpx

from app.connectors.base import AssetUpsert, BaseConnector, RawAsset
from app.connectors.registry import register_connector

GRAPH_TOKEN_URL = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
GRAPH_DEVICES_URL = "https://graph.microsoft.com/v1.0/deviceManagement/managedDevices"


@register_connector
class IntuneConnector(BaseConnector):
    connector_type = "intune"

    def __init__(self, tenant_id: UUID, config: dict) -> None:
        """
        config keys:
          - azure_tenant_id: Azure AD tenant ID
          - client_id: Azure App Registration client ID
          - client_secret: Azure App Registration client secret
        """
        super().__init__(tenant_id, config)
        self._token: str | None = None

    async def authenticate(self) -> None:
        url = GRAPH_TOKEN_URL.format(tenant_id=self.config["azure_tenant_id"])
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.config["client_id"],
                    "client_secret": self.config["client_secret"],
                    "scope": "https://graph.microsoft.com/.default",
                },
            )
            resp.raise_for_status()
            self._token = resp.json()["access_token"]

    async def fetch_assets(self) -> AsyncIterator[RawAsset]:
        if not self._token:
            raise RuntimeError("Must call authenticate() first")

        headers = {"Authorization": f"Bearer {self._token}"}
        url: str | None = GRAPH_DEVICES_URL

        async with httpx.AsyncClient(timeout=30.0) as client:
            while url:
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                data = resp.json()

                for device in data.get("value", []):
                    yield RawAsset(
                        external_id=device.get("id", ""),
                        raw_data=device,
                    )

                # OData nextLink pagination
                url = data.get("@odata.nextLink")

    def normalize(self, raw: RawAsset) -> AssetUpsert:
        d = raw.raw_data
        os_type = d.get("operatingSystem", "").lower()

        if "mac" in os_type:
            asset_type = "mac"
        elif "iphone" in os_type:
            asset_type = "iphone"
        elif "ipad" in os_type:
            asset_type = "ipad"
        elif "windows" in os_type:
            asset_type = "windows_pc"
        else:
            asset_type = "unknown_device"

        attributes = {
            "model": d.get("model"),
            "manufacturer": d.get("manufacturer"),
            "os": d.get("operatingSystem"),
            "os_version": d.get("osVersion"),
            "compliance_state": d.get("complianceState"),
            "enrollment_type": d.get("deviceEnrollmentType"),
            "last_sync": d.get("lastSyncDateTime"),
            "managed_device_name": d.get("managedDeviceName"),
            "azure_ad_device_id": d.get("azureADDeviceId"),
            "intune_id": raw.external_id,
        }
        attributes = {k: v for k, v in attributes.items() if v is not None}

        return AssetUpsert(
            serial_number=d["serialNumber"],
            asset_type=asset_type,
            attributes=attributes,
            external_id=raw.external_id,
            source="intune",
        )
