# PROJECT: NicheArbitrage & Market Pulse Engine (`niche-pulse`)

## 1. Motivation & Dual Strategic Goal
This project serves two clear goals:
1. **Market Intelligence & Niche Arbitrage Radar:** Automate the discovery, historical price tracking, and real net-profit calculation of opportunities in secondhand marketplaces (starting with **broken/for-parts Game Boy Color consoles**, and extensible to **camera lenses** or other technical niches). The system eliminates manual deal hunting, stores price time series per category and model, computes true net margin (after replacement parts, shipping, platform fees, and income tax), and sends instant Telegram alerts whenever a listing falls below the profitable buy threshold.
2. **Production Engineering Repository (Portfolio / Reference Project):** Build a modular, strictly typed, well-tested, and Dockerized Python system demonstrating software architecture best practices, async concurrency, extensible connector design, and market data analysis.

---

## 2. Architecture & Tech Stack
* **Language:** Python 3.11+ (strict typing with `typing` and `Pydantic v2`).
* **API & Backend:** `FastAPI` + `Uvicorn`.
* **Persistence:** `SQLModel` / `SQLAlchemy` on `SQLite` (for local development, ready for `PostgreSQL` in production via environment variable).
* **Concurrency & Ingestion:** `httpx` (async) + `BeautifulSoup4` / JSON parsers + rate limiting and retries (`tenacity`).
* **Notifications:** Telegram Bot API (direct `httpx` calls to `api.telegram.org`, with zero heavy SDK dependencies).
* **Testing & Quality:** `pytest`, `pytest-asyncio`, `ruff` (linter and formatter).
* **Deployment:** `Docker` and `docker-compose`.

---

## 3. V1 Scope (Functional MVP)

### Module A: Niche Management & Business Rules (`Catalog & Calculator`)
* Declarative configuration (YAML or database table) per item category (`ItemCategory`), starting with **`game-boy-color`**.
* Each category defines:
  * `include_keywords`: e.g. `["game boy color", "gameboy color"]`
  * `condition_keywords`: e.g. Spanish marketplace terms `["no enciende", "averiada", "piezas", "pantalla", "rotas", "sin tapa"]`
  * `exclude_keywords`: e.g. Spanish marketplace terms `["caja", "manual", "juego", "carcasa sola", "funda", "repro"]`
  * Financial parameters for the **Net-Profit Calculator** (monetary amounts in `EUR`, percentage rates as decimals in `[0.0, 1.0]`):
    * `estimated_resale_price`: Realistic resale price once repaired/modded (e.g. `75.00 EUR`).
    * `avg_repair_parts_cost`: Average cost of replacement parts (e.g. `12.00 EUR`).
    * `inbound_shipping_cost`: Default inbound shipping + buyer protection fee (e.g. `5.50 EUR`).
    * `packaging_cost`: Outbound packaging materials (e.g. `1.50 EUR`).
    * `platform_fee_pct`: Selling platform commission (`0.0` on Wallapop, `~0.11` on eBay).
    * `marginal_tax_rate_pct`: Estimated personal income tax (Spanish IRPF) on positive profit (e.g. `0.19` for occasional capital gains or `0.35` for regular trading activity).
* **Calculator Formula:**
  * `Platform_Fee = Resale_Price * Platform_Fee_Pct`
  * `Total_Cost = Listing_Price + Inbound_Shipping + Parts_Cost + Packaging + Platform_Fee`
  * `Gross_Profit = Resale_Price - Total_Cost`
  * `Net_Profit = Gross_Profit * (1 - Tax_Rate)` if `Gross_Profit > 0`, otherwise `Gross_Profit`
  * An alert is triggered only when `Net_Profit >= min_target_profit` (e.g. `>= 25.00 EUR` net).

### Module B: Extensible Ingestion Connectors (`Connectors`)
* Abstract interface `BaseMarketplaceConnector` defining `async def search(profile: SearchProfile) -> list[RawListing]`.
* **Connector 1 — eBay (`EbayConnector`):** Supports public eBay search RSS feeds / open search endpoints, extracting title, price, shipping cost, listing type (auction vs. buy-it-now), URL, and external ID.
* **Connector 2 — Wallapop (`WallapopConnector`):** Decoupled design ready to query structured search endpoints or ingest JSON snapshots with User-Agent rotation and configurable delays to avoid rate blocks.
* **Connector 3 — Mock/Local JSON (`LocalSnapshotConnector`):** Runs the full ingestion pipeline and automated tests without external network dependencies.

### Module C: Storage & Price History (`Storage & Price History`)
* Clean relational data model:
  * `ItemCategory`: Niche category (e.g. `game-boy-color`, future `canon-ef-lenses`).
  * `Listing`: Unique listing deduplicated by `(platform, external_id)`, tracking `first_seen_at`, `last_seen_at`, `status` (`active`, `reserved`, `sold`, `gone`), and `calculated_net_profit`.
  * `PriceHistory`: Historical record captured whenever a listing changes price or a daily aggregate category sample is recorded (enabling medians, minimums, and turnover/sell-through rate calculations).

### Module D: Telegram Alerts (`Notifier`)
* `TelegramNotifier` service sending a Markdown-formatted message whenever a new `Listing` arrives with `Net_Profit` above the configured threshold, including:
  * Platform, title, purchase price, estimated net profit (after parts and taxes), and direct listing URL.
  * Deduplication tracking (`notified_at`) to prevent duplicate alerts for the same listing.

### Module E: REST API (`FastAPI`)
* `GET /health`: Service and database health status.
* `POST /categories`: Create or update search rules and margin calculator parameters.
* `POST /ingest/{category_slug}`: Trigger a manual ingestion, margin evaluation, and alerting cycle.
* `GET /listings`: List opportunities filtered by category, status, and minimum net profit.
* `GET /analytics/{category_slug}/history`: Query historical mean/median price trends and turnover rate (listings moving to reserved/sold).

---

## 4. Iterative Roadmap (AI-Assisted Development)
* **Iteration 1 (Foundations):** Repository structure, `pyproject.toml`, `Docker`, `SQLModel` persistence models, and the net-profit calculator with `pytest` unit tests.
* **Iteration 2 (Connectors & Ingestion):** Implement `BaseMarketplaceConnector`, `LocalSnapshotConnector`, and `EbayConnector` with deduplication and price history tracking.
* **Iteration 3 (Telegram & API):** Integrate `TelegramNotifier`, FastAPI endpoints, and a lightweight periodic scheduler/runner.
* **Iteration 4 (Niche Expansion):** Add the Wallapop connector and a second niche profile (`canon-ef-lenses`) with an optical model parser.

---

## 5. Engineering Guidelines
* Maintain strict separation of concerns (`domain` / `connectors` / `services` / `api`).
* Never hardcode credentials (use `pydantic-settings` and `.env.example`).
* Every new feature must include unit tests under `tests/` covering edge cases (e.g. missing shipping cost, foreign currency listings, excluded keywords, and negative net-profit calculations).
