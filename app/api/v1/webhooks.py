"""
Stripe webhook handler (stub).

Production checklist before going live:
  1. Set STRIPE_WEBHOOK_SECRET in environment
  2. Register endpoint in Stripe Dashboard → Developers → Webhooks
     URL: https://api.assetdb.io/webhooks/stripe
     Events: checkout.session.completed, customer.subscription.updated,
             customer.subscription.deleted
  3. Replace the TODO stubs below with real Stripe SDK calls
"""
import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.plans import PLANS, get_plan
from app.db.session import get_db
from app.models.tenant import Tenant

router = APIRouter()
logger = logging.getLogger("assetdb.webhooks")


async def _verify_stripe_signature(payload: bytes, sig_header: str, secret: str) -> None:
    """
    Validate Stripe webhook signature (HMAC-SHA256).
    Raises HTTP 400 if invalid.
    """
    try:
        parts = {k: v for k, v in (p.split("=", 1) for p in sig_header.split(","))}
        timestamp = parts["t"]
        signatures = [v for k, v in parts.items() if k == "v1"]
        signed_payload = f"{timestamp}.{payload.decode()}".encode()
        expected = hmac.new(secret.encode(), signed_payload, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(expected, s) for s in signatures):
            raise ValueError("Signature mismatch")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid Stripe signature: {exc}",
        )


async def _apply_plan_to_tenant(tenant: Tenant, plan_key: str) -> None:
    """Copy plan limits from PLANS dict onto the Tenant row."""
    new_limits = get_plan(plan_key)
    tenant.plan = plan_key
    tenant.plan_asset_limit = new_limits.asset_limit
    tenant.plan_seat_limit = new_limits.seat_limit
    tenant.plan_connector_limit = new_limits.connector_limit
    tenant.plan_audit_retention_days = new_limits.audit_retention_days


@router.post("/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None, alias="stripe-signature"),
) -> dict:
    """
    Receive and process Stripe webhook events.

    Registered events:
      - checkout.session.completed      → activate paid plan
      - customer.subscription.updated   → handle upgrades/downgrades
      - customer.subscription.deleted   → revert to free
    """
    payload = await request.body()

    # Verify signature if secret is configured
    webhook_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", None)
    if webhook_secret and stripe_signature:
        await _verify_stripe_signature(payload, stripe_signature, webhook_secret)

    try:
        event = json.loads(payload)
    except json.JSONDecodeError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON")

    event_type = event.get("type", "")
    data = event.get("data", {}).get("object", {})

    logger.info("Stripe webhook received", extra={"event_type": event_type})

    # Use a fresh DB session (not a FastAPI dependency — webhook is outside request scope)
    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        if event_type == "checkout.session.completed":
            await _handle_checkout_completed(db, data)

        elif event_type == "customer.subscription.updated":
            await _handle_subscription_updated(db, data)

        elif event_type == "customer.subscription.deleted":
            await _handle_subscription_deleted(db, data)

        else:
            # Silently accept unhandled events — Stripe requires 200 response
            pass

        await db.commit()

    return {"received": True}


async def _handle_checkout_completed(db: AsyncSession, data: dict) -> None:
    """Activate the purchased plan when Stripe checkout completes."""
    stripe_customer_id = data.get("customer")
    # TODO: extract plan from metadata: data.get("metadata", {}).get("plan")
    plan_key = data.get("metadata", {}).get("plan", "starter")

    result = await db.execute(
        select(Tenant).where(Tenant.stripe_customer_id == stripe_customer_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        logger.warning("Stripe webhook: tenant not found for customer %s", stripe_customer_id)
        return

    await _apply_plan_to_tenant(tenant, plan_key)
    tenant.stripe_subscription_id = data.get("subscription")
    logger.info("Plan activated: tenant=%s plan=%s", tenant.slug, plan_key)


async def _handle_subscription_updated(db: AsyncSession, data: dict) -> None:
    """Handle plan upgrades and downgrades."""
    stripe_subscription_id = data.get("id")
    # TODO: resolve new plan from data["items"]["data"][0]["price"]["lookup_key"]
    plan_key = data.get("metadata", {}).get("plan", "starter")

    result = await db.execute(
        select(Tenant).where(Tenant.stripe_subscription_id == stripe_subscription_id)
    )
    tenant = result.scalar_one_or_none()
    if tenant:
        await _apply_plan_to_tenant(tenant, plan_key)


async def _handle_subscription_deleted(db: AsyncSession, data: dict) -> None:
    """Revert tenant to Free plan when subscription is cancelled."""
    stripe_subscription_id = data.get("id")

    result = await db.execute(
        select(Tenant).where(Tenant.stripe_subscription_id == stripe_subscription_id)
    )
    tenant = result.scalar_one_or_none()
    if tenant:
        await _apply_plan_to_tenant(tenant, "free")
        tenant.stripe_subscription_id = None
        logger.info("Subscription cancelled, reverted to free: tenant=%s", tenant.slug)
