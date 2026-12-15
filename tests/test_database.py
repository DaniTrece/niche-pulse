"""Persistence tests for SQLModel tables, constraints, and price history."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from niche_pulse.domain.models import (
    ItemCategory,
    Listing,
    ListingStatus,
    PriceHistory,
)


def test_persist_category_listing_and_price_history(
    db_session: Session,
    gbc_category: ItemCategory,
) -> None:
    db_session.add(gbc_category)
    db_session.commit()
    db_session.refresh(gbc_category)
    assert gbc_category.id is not None

    listing = Listing(
        category_id=gbc_category.id,
        platform="ebay",
        external_id="ebay-123456",
        title="Game Boy Color no enciende para piezas",
        url="https://www.ebay.es/itm/123456",
        price=22.0,
        shipping_cost=5.5,
        currency="EUR",
        status=ListingStatus.ACTIVE,
        calculated_net_profit=27.54,
    )
    db_session.add(listing)
    db_session.commit()
    db_session.refresh(listing)
    assert listing.id is not None

    listing_snapshot = PriceHistory(
        category_id=gbc_category.id,
        listing_id=listing.id,
        price=22.0,
        currency="EUR",
        is_aggregate=False,
    )
    daily_aggregate = PriceHistory(
        category_id=gbc_category.id,
        listing_id=None,
        price=34.5,
        currency="EUR",
        is_aggregate=True,
        sample_size=14,
    )
    db_session.add_all([listing_snapshot, daily_aggregate])
    db_session.commit()

    stored_category = db_session.exec(
        select(ItemCategory).where(ItemCategory.slug == "game-boy-color")
    ).one()
    stored_history = db_session.exec(select(PriceHistory)).all()

    assert stored_category.include_keywords == ["game boy color", "gameboy color"]
    assert len(stored_category.listings) == 1
    assert stored_category.listings[0].calculated_net_profit == pytest.approx(27.54)
    assert len(stored_history) == 2
    assert any(entry.is_aggregate and entry.sample_size == 14 for entry in stored_history)


def test_listing_platform_and_external_id_enforces_uniqueness(
    db_session: Session,
    gbc_category: ItemCategory,
) -> None:
    db_session.add(gbc_category)
    db_session.commit()
    db_session.refresh(gbc_category)
    assert gbc_category.id is not None

    first = Listing(
        category_id=gbc_category.id,
        platform="wallapop",
        external_id="wp-999",
        title="Game Boy Color averiada",
        url="https://es.wallapop.com/item/wp-999",
        price=20.0,
    )
    duplicate = Listing(
        category_id=gbc_category.id,
        platform="wallapop",
        external_id="wp-999",
        title="Game Boy Color averiada (duplicado)",
        url="https://es.wallapop.com/item/wp-999",
        price=18.0,
    )
    db_session.add(first)
    db_session.commit()

    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
