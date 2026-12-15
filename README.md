# niche-pulse

Async Python market intelligence and niche arbitrage engine for tracking secondhand markets, modeling historical price series, computing net resale profit after repair costs and taxes, and sending actionable alerts.

> **Current status:** Iteration 1 (Foundations) — package structure, SQLModel persistence (`ItemCategory`, `Listing`, `PriceHistory`), net-profit margin calculator with keyword filters, Docker setup, and unit tests.

## Architecture

```mermaid
flowchart LR
    subgraph Connectors["Connectors (Iteration 2 & 4)"]
        EBAY["eBay Connector"]
        WP["Wallapop Connector"]
        LOCAL["Local Snapshot Connector"]
    end

    subgraph Domain["Domain Layer (Iteration 1)"]
        CAT["ItemCategory Rules"]
        CALC["Net-Profit Calculator & Keyword Filter"]
    end

    subgraph Persistence["Storage Layer (Iteration 1)"]
        DB[("SQLite / PostgreSQL\nItemCategory · Listing · PriceHistory")]
    end

    subgraph Delivery["API & Alerts (Iteration 3)"]
        API["FastAPI REST API"]
        TG["Telegram Notifier"]
    end

    Connectors --> CALC
    CAT --> CALC
    CALC --> DB
    DB --> API
    DB --> TG
```

## Project Layout

```text
niche-pulse/
├── SPEC.md                        # Product and iterative roadmap specification
├── pyproject.toml                 # Dependencies, pytest, and ruff configuration
├── .env.example                   # Environment variable template
├── Dockerfile                     # Container image definition
├── docker-compose.yml             # Local container orchestration
├── src/niche_pulse/
│   ├── __main__.py                # Database bootstrap entrypoint
│   ├── core/
│   │   ├── config.py              # Pydantic Settings loaded from environment
│   │   └── database.py            # SQLite / PostgreSQL engine and session helpers
│   └── domain/
│       ├── models.py              # SQLModel tables and game-boy-color preset
│       └── calculator.py          # Net-profit breakdown and keyword eligibility filter
└── tests/
    ├── conftest.py                # Shared DB and category fixtures
    ├── test_calculator.py         # Margin, tax, shipping, currency, and keyword tests
    └── test_database.py           # SQLModel persistence and deduplication tests
```

## Net-Profit Formula

For any listing matching a category's currency and keyword rules:

```text
platform_fee = estimated_resale_price * platform_fee_pct
total_cost   = listing_price + inbound_shipping + parts_cost + packaging_cost + platform_fee
gross_profit = estimated_resale_price - total_cost
tax          = gross_profit * marginal_tax_rate_pct   (if gross_profit > 0 else 0)
net_profit   = gross_profit - tax
```

If a listing does not specify shipping (`shipping_cost=None`), the calculator falls back to the category's configured `inbound_shipping_cost`. An opportunity is marked profitable when `net_profit >= min_target_profit`.

## Quickstart

### 1. Environment setup

```bash
cp .env.example .env
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

### 2. Run tests and linter

```bash
pytest
ruff check src tests
```

### 3. Initialize the local SQLite database

```bash
python -m niche_pulse
```

### 4. Run with Docker

```bash
docker compose up --build
```
