"""
Integration tests for the /api/v1/assets endpoints.
Requires a live test database (see conftest.py).
"""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


# Additional integration tests would seed a tenant + user,
# obtain a JWT, then exercise the full CRUD flow:
#
# async def test_create_and_list_asset(client, auth_headers):
#     # POST /api/v1/asset-types
#     # POST /api/v1/assets
#     # GET  /api/v1/assets
#     # GET  /api/v1/assets/{id}
#     # PUT  /api/v1/assets/{id}
#     # GET  /api/v1/audit-log
#     # DELETE /api/v1/assets/{id}
