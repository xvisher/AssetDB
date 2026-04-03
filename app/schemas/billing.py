from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class PlanLimitsSchema(BaseModel):
    asset_limit: int    # -1 = unlimited
    seat_limit: int
    connector_limit: int
    audit_retention_days: int
    monthly_price_usd: int   # cents
    display_price: str


class PlanResponse(BaseModel):
    key: str
    name: str
    limits: PlanLimitsSchema
    features: list[str]


class UsageCountsSchema(BaseModel):
    assets: int
    seats: int
    connectors: int


class UsagePctSchema(BaseModel):
    assets: float | None     # None when unlimited
    seats: float | None
    connectors: float | None


class BillingUsageResponse(BaseModel):
    plan: str
    limits: PlanLimitsSchema
    usage: UsageCountsSchema
    pct: UsagePctSchema
    plan_expires_at: datetime | None
    stripe_customer_id: str | None


class SubscribeRequest(BaseModel):
    plan: str    # "free" | "starter" | "professional" | "enterprise"


class SubscribeResponse(BaseModel):
    plan: str
    checkout_url: str | None = None   # populated when Stripe is integrated
    message: str
