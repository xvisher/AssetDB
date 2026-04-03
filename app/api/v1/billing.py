from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.plans import PLAN_ORDER, PLANS, get_plan, is_unlimited
from app.core.quota import get_current_usage
from app.core.rbac import Role, TokenData, require_role
from app.db.session import get_db
from app.models.tenant import Tenant
from app.schemas.billing import (
    BillingUsageResponse,
    PlanLimitsSchema,
    PlanResponse,
    SubscribeRequest,
    SubscribeResponse,
    UsageCountsSchema,
    UsagePctSchema,
)

router = APIRouter()

# Human-readable feature bullets per plan (shown on pricing page)
_PLAN_FEATURES: dict[str, list[str]] = {
    "free": [
        "Up to 25 active assets",
        "2 user seats",
        "Manual asset entry only",
        "30-day audit log",
        "Community support",
    ],
    "starter": [
        "Up to 150 active assets",
        "5 user seats",
        "1 automated connector (ABM, Jamf, or Intune)",
        "Scheduled syncs",
        "90-day audit log",
        "Email support",
    ],
    "professional": [
        "Up to 500 active assets",
        "20 user seats",
        "3 simultaneous connectors",
        "Jira ticket integration",
        "JSONB attribute search",
        "1-year audit log",
        "Priority email support",
    ],
    "enterprise": [
        "Unlimited assets",
        "Unlimited user seats",
        "All connectors, unlimited",
        "7-year audit log (compliance-ready)",
        "SSO / SAML (coming soon)",
        "Custom asset attribute schemas",
        "Dedicated Slack support + SLA",
    ],
}

_PLAN_NAMES: dict[str, str] = {
    "free": "Free",
    "starter": "Starter",
    "professional": "Professional",
    "enterprise": "Enterprise",
}


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans() -> list[PlanResponse]:
    """
    Public endpoint — returns all available plans with prices and features.
    No authentication required (used on the pricing/marketing page).
    """
    return [
        PlanResponse(
            key=key,
            name=_PLAN_NAMES[key],
            limits=PlanLimitsSchema(**PLANS[key].__dict__),
            features=_PLAN_FEATURES[key],
        )
        for key in PLAN_ORDER
    ]


@router.get("/usage", response_model=BillingUsageResponse)
async def get_usage(
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> BillingUsageResponse:
    """Return the current tenant's live usage counts vs their plan limits."""
    tenant = await db.get(Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")

    usage = await get_current_usage(db, current_user.tenant_id)
    plan_limits = get_plan(tenant.plan)

    def pct(used: int, limit: int) -> float | None:
        if is_unlimited(limit):
            return None
        return round(used / limit * 100, 1) if limit > 0 else 0.0

    return BillingUsageResponse(
        plan=tenant.plan,
        limits=PlanLimitsSchema(**plan_limits.__dict__),
        usage=UsageCountsSchema(**usage),
        pct=UsagePctSchema(
            assets=pct(usage["assets"], plan_limits.asset_limit),
            seats=pct(usage["seats"], plan_limits.seat_limit),
            connectors=pct(usage["connectors"], plan_limits.connector_limit),
        ),
        plan_expires_at=tenant.plan_expires_at,
        stripe_customer_id=tenant.stripe_customer_id,
    )


@router.post("/subscribe", response_model=SubscribeResponse)
async def subscribe(
    body: SubscribeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.admin)),
) -> SubscribeResponse:
    """
    Change the plan for this tenant.

    Currently a stub — in production this creates a Stripe Checkout Session
    and returns the checkout_url. The actual plan activation happens via the
    /webhooks/stripe endpoint once payment is confirmed.

    Downgrading to Free is applied immediately without Stripe.
    """
    if body.plan not in PLANS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown plan '{body.plan}'. Valid plans: {list(PLANS.keys())}",
        )

    tenant = await db.get(Tenant, current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")

    # Immediate downgrade to free (no payment required)
    if body.plan == "free":
        new_limits = PLANS["free"]
        tenant.plan = "free"
        tenant.plan_asset_limit = new_limits.asset_limit
        tenant.plan_seat_limit = new_limits.seat_limit
        tenant.plan_connector_limit = new_limits.connector_limit
        tenant.plan_audit_retention_days = new_limits.audit_retention_days
        tenant.stripe_subscription_id = None
        return SubscribeResponse(
            plan="free",
            message="Downgraded to Free plan. Note: usage above Free limits is preserved "
                    "but no new assets/users/connectors can be added until within limits.",
        )

    # Paid plans — stub: return a placeholder checkout URL
    # TODO: create Stripe Checkout Session here and return real URL
    return SubscribeResponse(
        plan=body.plan,
        checkout_url=f"https://billing.assetdb.io/checkout?plan={body.plan}&tenant={tenant.slug}",
        message=f"Redirecting to checkout for the {_PLAN_NAMES[body.plan]} plan "
                f"({PLANS[body.plan].display_price}).",
    )
