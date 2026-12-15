"""CLI entrypoint for initializing the local niche-pulse database."""

import logging

from niche_pulse.core.config import get_settings
from niche_pulse.core.database import create_db_engine, init_db


def main() -> None:
    """Initialize database schema using configured environment settings."""
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    logger = logging.getLogger(__name__)

    engine = create_db_engine(settings.database_url, echo=settings.sql_echo)
    init_db(engine)
    logger.info("Initialized niche-pulse database at %s", settings.database_url)


if __name__ == "__main__":
    main()
