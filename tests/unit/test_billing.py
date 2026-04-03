"""
Unit tests for pricing plan definitions and quota enforcement logic.
No database required — quota functions are tested with mock sessions.
"""
import os
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("ENCRYPTION_KEY", "test-enc-key-32bytes-unit-tests!")

from fastapi import HTTPException

from app.core.plans import PLAN_ORDER, PLANS, get_plan, is_unlimited


# ---------------------------------------------------------------------------
# Plan definition tests
# ---------------------------------------------------------------------------

def test_all_plans_defined():
    assert set(PLANS.keys()) == {"free", "starter", "professional", "enterprise"}


def test_plan_order_is_ascending():
    assert PLAN_ORDER == ["free", "starter", "professional", "enterprise"]


def test_free_plan_limits():
    p = PLANS["free"]
    assert p.asset_limit == 25
    assert p.seat_limit == 2
    assert p.connector_limit == 0
    assert p.audit_retention_days == 30
    assert p.monthly_price_usd == 0


def test_starter_plan_limits():
    p = PLANS["starter"]
    assert p.asset_limit == 150
    assert p.seat_limit == 5
    assert p.connector_limit == 1
    assert p.audit_retention_days == 90
    assert p.monthly_price_usd == 4900


def test_professional_plan_limits():
    p = PLANS["professional"]
    assert p.asset_limit == 500
    assert p.seat_limit == 20
    assert p.connector_limit == 3
    assert p.audit_retention_days == 365
    assert p.monthly_price_usd == 14900


def test_enterprise_plan_is_unlimited():
    p = PLANS["enterprise"]
    assert is_unlimited(p.asset_limit)
    assert is_unlimited(p.seat_limit)
    assert is_unlimited(p.connector_limit)
    assert p.audit_retention_days == 2555
    assert p.monthly_price_usd == 49900


def test_get_plan_returns_correct_tier():
    assert get_plan("starter") == PLANS["starter"]
    assert get_plan("enterprise") == PLANS["enterprise"]


def test_get_plan_defaults_to_free_for_unknown():
    assert get_plan("nonexistent") == PLANS["free"]
    assert get_plan("") == PLANS["free"]


def test_is_unlimited():
    assert is_unlimited(-1) is True
    assert is_unlimited(0) is False
    assert is_unlimited(500) is False


def test_paid_plans_are_more_permissive_than_free():
    free = PLANS["free"]
    for key in ["starter", "professional", "enterprise"]:
        paid = PLANS[key]
        assert paid.asset_limit > free.asset_limit or is_unlimited(paid.asset_limit)
        assert paid.seat_limit > free.seat_limit or is_unlimited(paid.seat_limit)
        assert paid.audit_retention_days > free.audit_retention_days


# ---------------------------------------------------------------------------
# Quota enforcement tests (mock DB scalar calls)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_asset_quota_allows_under_limit():
    from app.core.quota import check_asset_quota

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=10)  # 10 assets, limit 25

    # Should not raise
    await check_asset_quota(db, uuid4(), 25)


@pytest.mark.asyncio
async def test_check_asset_quota_blocks_at_limit():
    from app.core.quota import check_asset_quota

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=25)  # at limit

    with pytest.raises(HTTPException) as exc_info:
        await check_asset_quota(db, uuid4(), 25)
    assert exc_info.value.status_code == 402
    assert "Asset limit reached" in exc_info.value.detail


@pytest.mark.asyncio
async def test_check_asset_quota_skips_for_unlimited():
    from app.core.quota import check_asset_quota

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=99999)

    # Enterprise (-1) — should never raise regardless of count
    await check_asset_quota(db, uuid4(), -1)
    db.scalar.assert_not_called()


@pytest.mark.asyncio
async def test_check_connector_quota_blocks_free_tier():
    from app.core.quota import check_connector_quota

    db = AsyncMock()

    with pytest.raises(HTTPException) as exc_info:
        await check_connector_quota(db, uuid4(), 0)  # Free plan: 0 connectors
    assert exc_info.value.status_code == 402
    assert "Free plan" in exc_info.value.detail
    db.scalar.assert_not_called()  # short-circuit before DB query


@pytest.mark.asyncio
async def test_check_connector_quota_blocks_at_limit():
    from app.core.quota import check_connector_quota

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=1)  # 1 connector enabled, limit 1 (Starter)

    with pytest.raises(HTTPException) as exc_info:
        await check_connector_quota(db, uuid4(), 1)
    assert exc_info.value.status_code == 402
    assert "Connector limit reached" in exc_info.value.detail


@pytest.mark.asyncio
async def test_check_seat_quota_blocks_at_limit():
    from app.core.quota import check_seat_quota

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=2)  # 2 seats, limit 2 (Free)

    with pytest.raises(HTTPException) as exc_info:
        await check_seat_quota(db, uuid4(), 2)
    assert exc_info.value.status_code == 402
    assert "Seat limit reached" in exc_info.value.detail


# ---------------------------------------------------------------------------
# Plans endpoint (no DB needed — pure function)
# ---------------------------------------------------------------------------

def test_plan_response_structure():
    """Verify the billing schema can be constructed from PLANS dict."""
    from app.schemas.billing import PlanLimitsSchema, PlanResponse

    for key in PLAN_ORDER:
        plan = PLANS[key]
        response = PlanResponse(
            key=key,
            name=key.capitalize(),
            limits=PlanLimitsSchema(**plan.__dict__),
            features=["feature 1"],
        )
        assert response.key == key
        assert response.limits.monthly_price_usd == plan.monthly_price_usd
