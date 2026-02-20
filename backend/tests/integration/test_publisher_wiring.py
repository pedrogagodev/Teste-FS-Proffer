from app.presentation.app import create_app
from app.presentation.dependencies import get_message_publisher
import pytest
from fastapi.testclient import TestClient

def test_message_publisher_is_configured_on_startup():
    app = create_app()
    # test client triggers startup lifespan
    with TestClient(app):
        publisher = get_message_publisher()
        assert publisher is not None
