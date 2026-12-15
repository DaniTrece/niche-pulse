"""Domain and SQLModel persistence entities for categories, listings, and price history."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ListingStatus(StrEnum):
    """Lifecycle status of a tracked marketplace listing."""

    ACTIVE = "active"
    RESERVED = "reserved"
    SOLD = "sold"
    GONE = "gone"


class ItemCategory(SQLModel, table=True):
    """Declarative niche configuration holding keyword filters and financial parameters.

    Attributes:
        slug: Unique URL-safe category identifier (e.g., `game-boy-color`).
        name: Human-readable niche name.
        include_keywords: At least one keyword must appear in a candidate listing.
        condition_keywords: Optional condition hints indicating broken or for-parts units.
        exclude_keywords: Any match rejects the listing (e.g., empty boxes or manuals).
        estimated_resale_price: Expected selling price once repaired, in `currency`.
        avg_repair_parts_cost: Average replacement components cost, in `currency`.
        inbound_shipping_cost: Default inbound shipping + buyer protection cost, in `currency`.
        packaging_cost: Outbound packaging materials cost, in `currency`.
        platform_fee_pct: Selling platform fee as a decimal in [0.0, 1.0] (e.g., 0.11 for 11%).
        marginal_tax_rate_pct: Estimated income tax on positive profit in [0.0, 1.0].
        min_target_profit: Minimum net profit required to trigger an alert, in `currency`.
        currency: ISO 4217 currency code for all monetary values in this category.
    """

    __tablename__ = "item_categories"

    id: int | None = Field(default=None, primary_key=True)
    slug: str = Field(index=True, unique=True, min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=150)

    include_keywords: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    condition_keywords: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    exclude_keywords: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )

    estimated_resale_price: float = Field(ge=0.0)
    avg_repair_parts_cost: float = Field(default=0.0, ge=0.0)
    inbound_shipping_cost: float = Field(default=0.0, ge=0.0)
    packaging_cost: float = Field(default=0.0, ge=0.0)
    platform_fee_pct: float = Field(default=0.0, ge=0.0, le=1.0)
    marginal_tax_rate_pct: float = Field(default=0.19, ge=0.0, le=1.0)
    min_target_profit: float = Field(default=25.0, ge=0.0)
    currency: str = Field(default="EUR", min_length=3, max_length=3)

    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)

    listings: list["Listing"] = Relationship(back_populates="category")
    price_history: list["PriceHistory"] = Relationship(back_populates="category")


class Listing(SQLModel, table=True):
    """Deduplicated marketplace listing tracked over time.

    Listings are uniquely identified by `(platform, external_id)` so repeated
    ingestion cycles update timestamps and price history instead of duplicating rows.
    """

    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint(
            "platform",
            "external_id",
            name="uq_listing_platform_external_id",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="item_categories.id", index=True)
    platform: str = Field(index=True, min_length=1, max_length=50)
    external_id: str = Field(index=True, min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=1, max_length=500)

    price: float = Field(ge=0.0)
    shipping_cost: float | None = Field(default=None, ge=0.0)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    status: ListingStatus = Field(default=ListingStatus.ACTIVE, index=True)
    calculated_net_profit: float | None = Field(default=None)

    first_seen_at: datetime = Field(default_factory=_utc_now)
    last_seen_at: datetime = Field(default_factory=_utc_now)
    notified_at: datetime | None = Field(default=None)

    category: ItemCategory | None = Relationship(back_populates="listings")
    price_history: list["PriceHistory"] = Relationship(back_populates="listing")


class PriceHistory(SQLModel, table=True):
    """Historical price snapshot for an individual listing or a daily category aggregate.

    Attributes:
        category_id: Owning category identifier.
        listing_id: Listing identifier for per-item changes, or `None` for aggregates.
        price: Observed listing price or aggregated category metric, in `currency`.
        is_aggregate: True when this record stores a daily category-level sample.
        sample_size: Number of active listings included in an aggregate snapshot.
    """

    __tablename__ = "price_history"

    id: int | None = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="item_categories.id", index=True)
    listing_id: int | None = Field(default=None, foreign_key="listings.id", index=True)

    price: float = Field(ge=0.0)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    is_aggregate: bool = Field(default=False, index=True)
    sample_size: int | None = Field(default=None, ge=1)
    recorded_at: datetime = Field(default_factory=_utc_now, index=True)

    category: ItemCategory | None = Relationship(back_populates="price_history")
    listing: Listing | None = Relationship(back_populates="price_history")


def default_game_boy_color_category() -> ItemCategory:
    """Create the default `game-boy-color` niche configuration from the project spec."""
    return ItemCategory(
        slug="game-boy-color",
        name="Game Boy Color (Broken / For Parts)",
        include_keywords=["game boy color", "gameboy color"],
        condition_keywords=[
            "no enciende",
            "averiada",
            "piezas",
            "pantalla",
            "rotas",
            "sin tapa",
        ],
        exclude_keywords=[
            "caja",
            "manual",
            "juego",
            "carcasa sola",
            "funda",
            "repro",
        ],
        estimated_resale_price=75.0,
        avg_repair_parts_cost=12.0,
        inbound_shipping_cost=5.50,
        packaging_cost=1.50,
        platform_fee_pct=0.0,
        marginal_tax_rate_pct=0.19,
        min_target_profit=25.0,
        currency="EUR",
    )
