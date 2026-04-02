"""
Apple Business Manager (ABM) Connector

Auth flow:
  1. Generate a signed JWT (RS256) using the private key stored in config.
  2. POST to Apple's token endpoint to receive a bearer token.
  3. Use the bearer token to call the ABM Device Enrollment API.

ABM API reference: https://developer.apple.com/documentation/devicemanagement
Enrollment endpoint: https://mdmenrollment.apple.com/devices
"""
from __future__ import annotations

import time
from collections.abc import AsyncIterator
from uuid import UUID

import httpx

from app.connectors.base import AssetUpsert, BaseConnector, RawAsset, SyncResult
from app.connectors.registry import register_connector

# Mapping from ABM model identifiers to AssetDB type_keys
_MODEL_TYPE_MAP: dict[str, str] = {
    "macbookpro": "macbook_pro",
    "macbookair": "macbook_air",
    "macmini": "mac_mini",
    "macpro": "mac_pro",
    "imac": "imac",
    "iphone": "iphone",
    "ipad": "ipad",
    "appletv": "apple_tv",
}

ABM_TOKEN_URL = "https://appleid.apple.com/auth/oauth2/token"
ABM_DEVICES_URL = "https://mdmenrollment.apple.com/devices"


@register_connector
class ABMConnector(BaseConnector):
    connector_type = "abm"

    def __init__(self, tenant_id: UUID, config: dict) -> None:
        """
        config keys:
          - client_id: ABM OAuth2 client ID
          - team_id: Apple Developer Team ID
          - key_id: Private key ID
          - private_key_pem: PEM-encoded RS256 private key (from config, NOT hardcoded)
          - server_token: ABM MDM server token (alternative simpler auth)
        """
        super().__init__(tenant_id, config)
        self._bearer_token: str | None = None

    async def authenticate(self) -> None:
        """
        Exchange Apple private key JWT for a bearer token.

        For ABM Device Enrollment Program (DEP):
        - Use the server token (simpler) OR
        - Use OAuth2 private key JWT (for newer ABM integrations)
        """
        server_token = self.config.get("server_token")
        if server_token:
            # Simpler DEP server token auth
            self._bearer_token = server_token
            return

        # OAuth2 private key JWT flow
        try:
            from cryptography.hazmat.primitives.serialization import load_pem_private_key
            from jose import jwt as jose_jwt
        except ImportError as exc:
            raise RuntimeError("cryptography and python-jose are required for ABM OAuth2") from exc

        private_key_pem = self.config["private_key_pem"].encode()
        private_key = load_pem_private_key(private_key_pem, password=None)

        now = int(time.time())
        claims = {
            "iss": self.config["team_id"],
            "iat": now,
            "exp": now + 300,
            "aud": ABM_TOKEN_URL,
            "sub": self.config["client_id"],
        }
        client_jwt = jose_jwt.encode(
            claims,
            private_key,  # type: ignore[arg-type]
            algorithm="RS256",
            headers={"kid": self.config["key_id"]},
        )

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                ABM_TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                    "client_assertion": client_jwt,
                    "scope": "https://appleid.apple.com/auth/mdm-enrollment",
                },
            )
            resp.raise_for_status()
            self._bearer_token = resp.json()["access_token"]

    async def fetch_assets(self) -> AsyncIterator[RawAsset]:
        """
        Fetch all devices from the ABM DEP API with cursor-based pagination.
        The API uses X-ADM-Cursor header for pagination.
        """
        if not self._bearer_token:
            raise RuntimeError("Must call authenticate() before fetch_assets()")

        headers = {
            "Authorization": f"Bearer {self._bearer_token}",
            "X-Server-Protocol-Version": "3",
            "Content-Type": "application/json",
        }

        cursor: str | None = None
        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                if cursor:
                    headers["X-ADM-Cursor"] = cursor

                resp = await client.post(
                    ABM_DEVICES_URL,
                    headers=headers,
                    json={"limit": 100},
                )
                resp.raise_for_status()
                data = resp.json()

                for device in data.get("devices", []):
                    yield RawAsset(
                        external_id=device.get("device_id", device.get("serial_number", "")),
                        raw_data=device,
                    )

                cursor = resp.headers.get("X-ADM-Cursor")
                if not cursor or not data.get("devices"):
                    break

    def normalize(self, raw: RawAsset) -> AssetUpsert:
        """Map an ABM device record to the canonical AssetUpsert shape."""
        d = raw.raw_data
        model_raw = d.get("model", "").lower().replace(" ", "")

        # Derive asset_type from model string
        asset_type = "unknown_apple_device"
        for key, mapped in _MODEL_TYPE_MAP.items():
            if key in model_raw:
                asset_type = mapped
                break

        attributes = {
            "model": d.get("model"),
            "model_display": d.get("description"),
            "color": d.get("color"),
            "os": d.get("os"),
            "device_family": d.get("device_family"),
            "profile_status": d.get("profile_status"),
            "profile_uuid": d.get("profile_uuid"),
            "profile_assign_time": d.get("profile_assign_time"),
            "device_assigned_by": d.get("device_assigned_by"),
            "device_assigned_date": d.get("device_assigned_date"),
            "enrollment_status": "enrolled" if d.get("profile_status") == "pushed" else "pending",
        }
        # Strip None values
        attributes = {k: v for k, v in attributes.items() if v is not None}

        return AssetUpsert(
            serial_number=d["serial_number"],
            asset_type=asset_type,
            attributes=attributes,
            external_id=raw.external_id,
            source="abm",
        )
