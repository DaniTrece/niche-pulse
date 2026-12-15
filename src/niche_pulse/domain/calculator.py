"""Net-profit margin calculator and keyword eligibility filters for niche listings."""

import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field

from niche_pulse.domain.models import ItemCategory


class ListingCandidate(BaseModel):
    """Normalized listing input evaluated against a niche category's rules.

    Attributes:
        title: Public listing headline.
        price: Asking purchase price in `currency`.
        shipping_cost: Known inbound shipping cost, or `None` to fall back to the
            category's default `inbound_shipping_cost`.
        currency: ISO 4217 currency code (e.g., `EUR`).
        description: Optional listing body text also scanned by keyword filters.
    """

    model_config = ConfigDict(frozen=True)

    title: str = Field(min_length=1)
    price: float
    shipping_cost: float | None = None
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    description: str = ""


class MarginBreakdown(BaseModel):
    """Itemized financial breakdown for a candidate listing in the category currency."""

    model_config = ConfigDict(frozen=True)

    listing_price: float
    inbound_shipping: float
    parts_cost: float
    packaging_cost: float
    platform_fee: float
    total_cost: float
    gross_profit: float
    estimated_tax: float
    net_profit: float


class EvaluationResult(BaseModel):
    """Outcome of filtering and pricing a listing against an `ItemCategory`.

    Attributes:
        is_eligible: True when currency and keyword rules pass.
        is_profitable: True when eligible and `net_profit >= min_target_profit`.
        matches_condition: True when at least one `condition_keyword` is present.
        rejection_reason: Human-readable reason when `is_eligible` is False.
        breakdown: Financial breakdown when eligible, otherwise `None`.
    """

    model_config = ConfigDict(frozen=True)

    is_eligible: bool
    is_profitable: bool
    matches_condition: bool = False
    rejection_reason: str | None = None
    breakdown: MarginBreakdown | None = None


def _normalize_text(text: str) -> str:
    """Fold case, strip diacritics, and collapse whitespace for resilient matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", without_accents.casefold()).strip()


def _find_matching_keyword(normalized_text: str, keywords: list[str]) -> str | None:
    """Return the first keyword found as a whole phrase in `normalized_text`."""
    for keyword in keywords:
        normalized_kw = _normalize_text(keyword)
        if not normalized_kw:
            continue
        pattern = rf"(?<!\w){re.escape(normalized_kw)}(?!\w)"
        if re.search(pattern, normalized_text):
            return keyword
    return None


def calculate_margin_breakdown(
    *,
    listing_price: float,
    inbound_shipping: float,
    resale_price: float,
    parts_cost: float,
    packaging_cost: float,
    platform_fee_pct: float = 0.0,
    tax_rate: float = 0.19,
) -> MarginBreakdown:
    """Compute the full cost, tax, and net-profit breakdown for a flip.

    Income tax is applied only to positive gross profit:
    `net_profit = gross_profit * (1 - tax_rate)` when `gross_profit > 0`,
    and `net_profit = gross_profit` when `gross_profit <= 0`.

    Args:
        listing_price: Asking price of the item in the category currency.
        inbound_shipping: Inbound shipping and buyer protection cost.
        resale_price: Expected selling price once repaired.
        parts_cost: Estimated replacement parts cost.
        packaging_cost: Outbound packaging cost.
        platform_fee_pct: Selling platform fee as a decimal in [0.0, 1.0].
        tax_rate: Marginal income tax rate as a decimal in [0.0, 1.0].

    Returns:
        Frozen `MarginBreakdown` containing all intermediate and final amounts.

    Raises:
        ValueError: If any monetary input is negative or a rate is outside [0.0, 1.0].
    """
    monetary_inputs = (
        listing_price,
        inbound_shipping,
        resale_price,
        parts_cost,
        packaging_cost,
    )
    if any(value < 0 for value in monetary_inputs):
        raise ValueError("All monetary inputs must be non-negative.")
    if not 0.0 <= platform_fee_pct <= 1.0:
        raise ValueError("platform_fee_pct must be within [0.0, 1.0].")
    if not 0.0 <= tax_rate <= 1.0:
        raise ValueError("tax_rate must be within [0.0, 1.0].")

    platform_fee = resale_price * platform_fee_pct
    total_cost = listing_price + inbound_shipping + parts_cost + packaging_cost + platform_fee
    gross_profit = resale_price - total_cost
    estimated_tax = gross_profit * tax_rate if gross_profit > 0 else 0.0
    net_profit = gross_profit - estimated_tax

    return MarginBreakdown(
        listing_price=listing_price,
        inbound_shipping=inbound_shipping,
        parts_cost=parts_cost,
        packaging_cost=packaging_cost,
        platform_fee=platform_fee,
        total_cost=total_cost,
        gross_profit=gross_profit,
        estimated_tax=estimated_tax,
        net_profit=net_profit,
    )


def calculate_net_profit(
    *,
    listing_price: float,
    inbound_shipping: float,
    resale_price: float,
    parts_cost: float,
    packaging_cost: float,
    platform_fee_pct: float = 0.0,
    tax_rate: float = 0.19,
) -> float:
    """Compute net profit after all costs, platform fees, and estimated income tax.

    Args:
        listing_price: Asking price of the item in the category currency.
        inbound_shipping: Inbound shipping and buyer protection cost.
        resale_price: Expected selling price once repaired.
        parts_cost: Estimated replacement parts cost.
        packaging_cost: Outbound packaging cost.
        platform_fee_pct: Selling platform fee as a decimal in [0.0, 1.0].
        tax_rate: Marginal income tax rate as a decimal in [0.0, 1.0].

    Returns:
        Net profit in the category currency. Negative values indicate a loss.

    Raises:
        ValueError: If any monetary input is negative or a rate is outside [0.0, 1.0].
    """
    return calculate_margin_breakdown(
        listing_price=listing_price,
        inbound_shipping=inbound_shipping,
        resale_price=resale_price,
        parts_cost=parts_cost,
        packaging_cost=packaging_cost,
        platform_fee_pct=platform_fee_pct,
        tax_rate=tax_rate,
    ).net_profit


def _reject(reason: str) -> EvaluationResult:
    return EvaluationResult(
        is_eligible=False,
        is_profitable=False,
        rejection_reason=reason,
    )


def evaluate_listing(
    candidate: ListingCandidate,
    category: ItemCategory,
    *,
    require_condition: bool = False,
) -> EvaluationResult:
    """Evaluate a listing candidate against currency, keyword, and profit rules.

    When `candidate.shipping_cost` is `None`, the category's configured
    `inbound_shipping_cost` is used as a conservative estimate.

    Args:
        candidate: Listing title, description, price, shipping, and currency.
        category: Target niche configuration with keywords and financial parameters.
        require_condition: When True and `category.condition_keywords` is non-empty,
            listings without a condition keyword match are marked ineligible.

    Returns:
        `EvaluationResult` with eligibility flags, optional breakdown, and rejection reason.
    """
    if candidate.currency.upper() != category.currency.upper():
        return _reject(
            f"Unsupported currency '{candidate.currency.upper()}'; "
            f"expected '{category.currency.upper()}'."
        )

    searchable_text = _normalize_text(f"{candidate.title} {candidate.description}")

    excluded_match = _find_matching_keyword(searchable_text, category.exclude_keywords)
    if excluded_match is not None:
        return _reject(f"Excluded keyword matched: '{excluded_match}'.")

    if category.include_keywords and (
        _find_matching_keyword(searchable_text, category.include_keywords) is None
    ):
        return _reject("No include keyword matched.")

    matches_condition = (
        _find_matching_keyword(searchable_text, category.condition_keywords) is not None
    )
    if require_condition and category.condition_keywords and not matches_condition:
        return _reject("No condition keyword matched.")

    inbound_shipping = (
        candidate.shipping_cost
        if candidate.shipping_cost is not None
        else category.inbound_shipping_cost
    )
    breakdown = calculate_margin_breakdown(
        listing_price=candidate.price,
        inbound_shipping=inbound_shipping,
        resale_price=category.estimated_resale_price,
        parts_cost=category.avg_repair_parts_cost,
        packaging_cost=category.packaging_cost,
        platform_fee_pct=category.platform_fee_pct,
        tax_rate=category.marginal_tax_rate_pct,
    )

    return EvaluationResult(
        is_eligible=True,
        is_profitable=breakdown.net_profit >= category.min_target_profit,
        matches_condition=matches_condition,
        breakdown=breakdown,
    )
