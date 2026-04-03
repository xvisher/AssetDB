"""
Plan definitions — single source of truth for all pricing tiers.

Limits are stored directly on the Tenant model (denormalized) so enforcement
never requires a join. When a Stripe webhook fires on plan change, the webhook
handler copies the new limits from this dict onto the Tenant row.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PlanLimits:
    asset_limit: int           # -1 = unlimited
    seat_limit: int            # -1 = unlimited
    connector_limit: int       # -1 = unlimited; 0 = manual entry only
    audit_retention_days: int
    monthly_price_usd: int     # in cents, 0 = free
    display_price: str         # human-readable, e.g. "$49/mo"


# fmt: off
PLANS: dict[str, PlanLimits] = {
    "free": PlanLimits(
        asset_limit=25,
        seat_limit=2,
        connector_limit=0,        # no automated connectors on free
        audit_retention_days=30,
        monthly_price_usd=0,
        display_price="Free",
    ),
    "starter": PlanLimits(
        asset_limit=150,
        seat_limit=5,
        connector_limit=1,        # pick one: ABM, Jamf, or Intune
        audit_retention_days=90,
        monthly_price_usd=4900,   # $49/mo
        display_price="$49/mo",
    ),
    "professional": PlanLimits(
        asset_limit=500,
        seat_limit=20,
        connector_limit=3,        # e.g. ABM + Jamf + Jira
        audit_retention_days=365,
        monthly_price_usd=14900,  # $149/mo
        display_price="$149/mo",
    ),
    "enterprise": PlanLimits(
        asset_limit=-1,           # unlimited
        seat_limit=-1,
        connector_limit=-1,
        audit_retention_days=2555,  # ~7 years
        monthly_price_usd=49900,  # $499/mo
        display_price="$499/mo",
    ),
}
# fmt: on

# Ordered list for display purposes (cheapest to most expensive)
PLAN_ORDER = ["free", "starter", "professional", "enterprise"]


def get_plan(plan_key: str) -> PlanLimits:
    """Return the PlanLimits for a plan key, defaulting to free."""
    return PLANS.get(plan_key, PLANS["free"])


def is_unlimited(limit: int) -> bool:
    return limit == -1
