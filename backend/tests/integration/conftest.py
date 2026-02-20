import os
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient
from app.presentation.app import create_app
from app.presentation.dependencies import set_message_publisher, get_message_publisher


@pytest.fixture
def mock_publisher():
    m = AsyncMock()
    set_message_publisher(m)
    return m


@pytest.fixture
def valid_headers():
    return {"X-API-Key": "test-key-001"}


@pytest.fixture
def client(mock_publisher):
    os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://smartprice:smartprice@localhost:5432/smartprice")
    os.environ.setdefault("DATABASE_URL_SYNC", "postgresql://smartprice:smartprice@localhost:5432/smartprice")
    os.environ.setdefault("API_KEYS", '["test-key-001"]')
    app = create_app()
    app.dependency_overrides[get_message_publisher] = lambda: mock_publisher
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
