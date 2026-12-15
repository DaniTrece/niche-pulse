"""Shared pytest fixtures for domain and persistence tests."""

from collections.abc import Iterator

import pytest
from sqlalchemy.engine import Engine
from sqlmodel import Session

from niche_pulse.core.database import create_db_engine, init_db
from niche_pulse.domain.models import ItemCategory, default_game_boy_color_category


@pytest.fixture
def gbc_category() -> ItemCategory:
    return default_game_boy_color_category()


@pytest.fixture
def db_engine() -> Iterator[Engine]:
    engine = create_db_engine("sqlite:///:memory:")
    init_db(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Iterator[Session]:
    with Session(db_engine) as session:
        yield session
