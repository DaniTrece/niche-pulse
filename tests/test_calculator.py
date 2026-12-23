"""Unit tests for the net-profit calculator and keyword eligibility filters."""

import pytest

from niche_pulse.domain.calculator import (
    ListingCandidate,
    calculate_margin_breakdown,
    calculate_net_profit,
    evaluate_listing,
)
from niche_pulse.domain.models import ItemCategory


@pytest.mark.parametrize(
    (
        "listing_price",
        "inbound_shipping",
        "resale_price",
        "parts_cost",
        "packaging_cost",
        "platform_fee_pct",
        "tax_rate",
        "expected_net_profit",
    ),
    [
        # Wallapop (0% fee), 19% capital-gains tax (IRPF):
        # total_cost = 20 + 5.5 + 12 + 1.5 + 0 = 39.0 -> gross = 36.0 -> net = 36 * 0.81 = 29.16
        (20.0, 5.5, 75.0, 12.0, 1.5, 0.0, 0.19, 29.16),
        # eBay (11% fee on 75 = 8.25), 35% marginal income tax (IRPF):
        # total_cost = 20 + 5.5 + 12 + 1.5 + 8.25 = 47.25 -> gross = 27.75 -> net = 27.75 * 0.65
        (20.0, 5.5, 75.0, 12.0, 1.5, 0.11, 0.35, 18.0375),
        # Zero tax rate: gross = 75 - (25 + 0 + 10 + 1 + 0) = 39.0
        (25.0, 0.0, 75.0, 10.0, 1.0, 0.0, 0.0, 39.0),
        # Break-even: gross = 0.0 -> net = 0.0
        (56.0, 5.5, 75.0, 12.0, 1.5, 0.0, 0.35, 0.0),
        # Loss scenario: no income tax charged on negative gross profit
        # total_cost = 70 + 5.5 + 12 + 1.5 + 0 = 89.0 -> gross = -14.0 -> net = -14.0
        (70.0, 5.5, 75.0, 12.0, 1.5, 0.0, 0.35, -14.0),
    ],
    ids=[
        "wallapop_19pct_tax",
        "ebay_11pct_fee_35pct_tax",
        "zero_shipping_zero_tax",
        "break_even",
        "negative_profit_no_tax_refund",
    ],
)
def test_calculate_net_profit_scenarios_returns_expected_margin(
    listing_price: float,
    inbound_shipping: float,
    resale_price: float,
    parts_cost: float,
    packaging_cost: float,
    platform_fee_pct: float,
    tax_rate: float,
    expected_net_profit: float,
) -> None:
    net_profit = calculate_net_profit(
        listing_price=listing_price,
        inbound_shipping=inbound_shipping,
        resale_price=resale_price,
        parts_cost=parts_cost,
        packaging_cost=packaging_cost,
        platform_fee_pct=platform_fee_pct,
        tax_rate=tax_rate,
    )

    assert net_profit == pytest.approx(expected_net_profit)


@pytest.mark.parametrize(
    ("kwargs", "error_match"),
    [
        ({"listing_price": -1.0}, "monetary"),
        ({"inbound_shipping": -0.5}, "monetary"),
        ({"resale_price": -10.0}, "monetary"),
        ({"parts_cost": -2.0}, "monetary"),
        ({"packaging_cost": -0.1}, "monetary"),
        ({"platform_fee_pct": -0.01}, "platform_fee_pct"),
        ({"platform_fee_pct": 1.05}, "platform_fee_pct"),
        ({"tax_rate": -0.1}, "tax_rate"),
        ({"tax_rate": 1.2}, "tax_rate"),
    ],
    ids=[
        "negative_listing_price",
        "negative_shipping",
        "negative_resale_price",
        "negative_parts_cost",
        "negative_packaging_cost",
        "negative_platform_fee",
        "platform_fee_above_one",
        "negative_tax_rate",
        "tax_rate_above_one",
    ],
)
def test_calculate_margin_breakdown_invalid_inputs_raises_value_error(
    kwargs: dict[str, float],
    error_match: str,
) -> None:
    base_args = {
        "listing_price": 20.0,
        "inbound_shipping": 5.5,
        "resale_price": 75.0,
        "parts_cost": 12.0,
        "packaging_cost": 1.5,
        "platform_fee_pct": 0.0,
        "tax_rate": 0.19,
    }
    base_args.update(kwargs)

    with pytest.raises(ValueError, match=error_match):
        calculate_margin_breakdown(**base_args)


@pytest.mark.parametrize(
    ("title", "description", "expected_reason_fragment"),
    [
        ("Game Boy Color caja vacia original", "", "caja"),
        ("Game Boy Color solo caja y manual", "", "caja"),
        ("Manual instrucciones Game Boy Color", "", "manual"),
        ("Juego Pokemon para Game Boy Color", "", "juego"),
        ("Game Boy Color carcasa sola transparente", "", "carcasa sola"),
        ("Funda protectora Gameboy Color", "", "funda"),
        ("Game Boy Color repro aliexpress", "", "repro"),
        ("Game Boy Color cája original", "", "caja"),
        ("Game Boy Color averiada", "Se vende solo la caja vacia", "caja"),
        ("Nintendo Game Boy Pocket no enciende", "", "include keyword"),
        ("Consola retro rota para piezas", "", "include keyword"),
    ],
    ids=[
        "empty_box_title",
        "box_and_manual",
        "manual_only",
        "game_cartridge",
        "shell_only",
        "carrying_case",
        "repro_unit",
        "accented_exclude_keyword",
        "exclude_keyword_in_description",
        "wrong_console_model",
        "missing_include_keyword",
    ],
)
def test_evaluate_listing_excluded_or_irrelevant_listings_marked_ineligible(
    gbc_category: ItemCategory,
    title: str,
    description: str,
    expected_reason_fragment: str,
) -> None:
    candidate = ListingCandidate(
        title=title,
        description=description,
        price=15.0,
        shipping_cost=5.5,
        currency="EUR",
    )

    result = evaluate_listing(candidate, gbc_category)

    assert result.is_eligible is False
    assert result.is_profitable is False
    assert result.breakdown is None
    assert result.rejection_reason is not None
    assert expected_reason_fragment in result.rejection_reason.lower()


@pytest.mark.parametrize(
    ("price", "shipping_cost", "expected_shipping", "expected_profitable"),
    [
        # Unknown shipping falls back to category.inbound_shipping_cost (5.50):
        # gross = 75 - (20 + 5.5 + 12 + 1.5) = 36 -> net = 29.16 >= 25.0
        (20.0, None, 5.5, True),
        # Free shipping explicitly set to 0.0 (does NOT fall back to 5.50):
        # gross = 75 - (25 + 0 + 12 + 1.5) = 36.5 -> net = 29.565 >= 25.0
        (25.0, 0.0, 0.0, True),
        # Margin below min_target_profit (25.0):
        # gross = 75 - (30 + 5.5 + 12 + 1.5) = 26 -> net = 21.06 < 25.0
        (30.0, None, 5.5, False),
        # High custom shipping pushes margin below threshold:
        # gross = 75 - (20 + 15 + 12 + 1.5) = 26.5 -> net = 21.465 < 25.0
        (20.0, 15.0, 15.0, False),
        # Unprofitable negative net margin:
        # gross = 75 - (65 + 5.5 + 12 + 1.5) = -9.0 -> net = -9.0 < 25.0
        (65.0, None, 5.5, False),
    ],
    ids=[
        "unknown_shipping_uses_category_default_and_profitable",
        "explicit_free_shipping_overrides_default",
        "margin_below_threshold",
        "high_shipping_below_threshold",
        "negative_margin_not_profitable",
    ],
)
def test_evaluate_listing_shipping_and_profit_threshold(
    gbc_category: ItemCategory,
    price: float,
    shipping_cost: float | None,
    expected_shipping: float,
    expected_profitable: bool,
) -> None:
    candidate = ListingCandidate(
        title="GAMEBOY COLOR averiada no enciende",
        price=price,
        shipping_cost=shipping_cost,
        currency="EUR",
    )

    result = evaluate_listing(candidate, gbc_category)

    assert result.is_eligible is True
    assert result.breakdown is not None
    assert result.breakdown.inbound_shipping == pytest.approx(expected_shipping)
    assert result.is_profitable is expected_profitable
    assert result.matches_condition is True


@pytest.mark.parametrize(
    "currency",
    ["USD", "GBP", "JPY"],
    ids=["usd", "gbp", "jpy"],
)
def test_evaluate_listing_foreign_currency_is_rejected(
    gbc_category: ItemCategory,
    currency: str,
) -> None:
    candidate = ListingCandidate(
        title="Game Boy Color averiada para piezas",
        price=15.0,
        shipping_cost=5.0,
        currency=currency,
    )

    result = evaluate_listing(candidate, gbc_category)

    assert result.is_eligible is False
    assert result.is_profitable is False
    assert result.breakdown is None
    assert result.rejection_reason is not None
    assert currency in result.rejection_reason


def test_evaluate_listing_require_condition_filters_working_units(
    gbc_category: ItemCategory,
) -> None:
    working_candidate = ListingCandidate(
        title="Game Boy Color morada funcionando perfectamente",
        price=20.0,
        shipping_cost=5.5,
        currency="EUR",
    )

    permissive_result = evaluate_listing(working_candidate, gbc_category)
    strict_result = evaluate_listing(
        working_candidate,
        gbc_category,
        require_condition=True,
    )

    assert permissive_result.is_eligible is True
    assert permissive_result.matches_condition is False
    assert strict_result.is_eligible is False
    assert strict_result.is_profitable is False
    assert strict_result.rejection_reason is not None
    assert "condition keyword" in strict_result.rejection_reason.lower()
