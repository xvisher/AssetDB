"""
Jira Connector

This connector is primarily an outbound integration — it creates and links
Jira issues to AssetDB assets (e.g. repair tickets, offboarding tasks).
It does not bulk-import assets from Jira.

Auth: HTTP Basic (email + API token) or OAuth2 (3-legged).
API: Jira REST API v3 — https://developer.atlassian.com/cloud/jira/platform/rest/v3/
"""
from __future__ import annotations

import base64
from collections.abc import AsyncIterator
from uuid import UUID

import httpx

from app.connectors.base import AssetUpsert, BaseConnector, RawAsset, SyncResult
from app.connectors.registry import register_connector


@register_connector
class JiraConnector(BaseConnector):
    connector_type = "jira"

    def __init__(self, tenant_id: UUID, config: dict) -> None:
        """
        config keys:
          - base_url: e.g. "https://yourorg.atlassian.net"
          - email: Jira account email
          - api_token: Jira API token
          - project_key: Default project for asset-linked issues
        """
        super().__init__(tenant_id, config)
        self._auth_header: str | None = None

    async def authenticate(self) -> None:
        token = base64.b64encode(
            f"{self.config['email']}:{self.config['api_token']}".encode()
        ).decode()
        self._auth_header = f"Basic {token}"

    async def fetch_assets(self) -> AsyncIterator[RawAsset]:
        # Jira is an outbound connector — not used for asset ingestion.
        # Yielding nothing keeps the base sync() compatible.
        return
        yield  # makes this an async generator

    def normalize(self, raw: RawAsset) -> AssetUpsert:
        raise NotImplementedError("JiraConnector does not ingest assets from Jira")

    async def sync(self, db_session) -> SyncResult:
        # Jira sync is a no-op — tickets are created on demand, not via bulk sync.
        return SyncResult()

    # ------------------------------------------------------------------
    # Jira-specific outbound operations
    # ------------------------------------------------------------------

    async def create_asset_ticket(
        self,
        asset_serial: str,
        summary: str,
        issue_type: str = "Task",
        description: str = "",
    ) -> dict:
        """Create a Jira issue linked to an asset."""
        if not self._auth_header:
            await self.authenticate()

        payload = {
            "fields": {
                "project": {"key": self.config["project_key"]},
                "summary": f"[Asset: {asset_serial}] {summary}",
                "issuetype": {"name": issue_type},
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {"type": "paragraph", "content": [{"type": "text", "text": description}]}
                    ],
                },
            }
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.config['base_url']}/rest/api/3/issue",
                headers={
                    "Authorization": self._auth_header,
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    async def get_issue(self, issue_key: str) -> dict:
        if not self._auth_header:
            await self.authenticate()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.config['base_url']}/rest/api/3/issue/{issue_key}",
                headers={"Authorization": self._auth_header},
            )
            resp.raise_for_status()
            return resp.json()
