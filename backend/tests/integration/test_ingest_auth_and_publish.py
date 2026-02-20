from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import create_engine, text

from app.infra.config import settings


PAYLOAD = {
    "prices": [
        {
            "sku": "MED-101",
            "competitor": "A",
            "price": 5.0,
        }
    ]
}


def _insert_pending_suggestion() -> tuple[UUID, UUID, Decimal, Decimal]:
    return _insert_suggestion(status="pending")


def _insert_suggestion(status: str) -> tuple[UUID, UUID, Decimal, Decimal]:
    suggestion_id = uuid4()
    product_id = uuid4()
    sku = f"MED-APPROVE-{uuid4().hex[:8].upper()}"
    current_price = Decimal("14.50")
    suggested_price = Decimal("17.25")

    engine = create_engine(settings.database_url_sync)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO products (id, sku, name, cost_price, current_sales_price)
                VALUES (:id, :sku, :name, :cost_price, :current_sales_price)
                """
            ),
            {
                "id": product_id,
                "sku": sku,
                "name": "Approve Flow Test Product",
                "cost_price": Decimal("8.00"),
                "current_sales_price": current_price,
            },
        )
        conn.execute(
            text(
                """
                INSERT INTO price_suggestions (
                    id, product_id, current_price, suggested_price, market_average, status
                )
                VALUES (
                    :id, :product_id, :current_price, :suggested_price, :market_average, :status
                )
                """
            ),
            {
                "id": suggestion_id,
                "product_id": product_id,
                "current_price": current_price,
                "suggested_price": suggested_price,
                "market_average": Decimal("18.00"),
                "status": status,
            },
        )

    engine.dispose()
    return suggestion_id, product_id, current_price, suggested_price


def _load_state(suggestion_id: UUID, product_id: UUID) -> tuple[str, Decimal]:
    engine = create_engine(settings.database_url_sync)
    with engine.connect() as conn:
        suggestion_status = conn.execute(
            text("SELECT status FROM price_suggestions WHERE id = :suggestion_id"),
            {"suggestion_id": suggestion_id},
        ).scalar_one()
        product_price = conn.execute(
            text("SELECT current_sales_price FROM products WHERE id = :product_id"),
            {"product_id": product_id},
        ).scalar_one()

    engine.dispose()
    return str(suggestion_status), Decimal(str(product_price))


def test_ingest_requires_api_key(client):
    response = client.post("/prices/ingest", json=PAYLOAD)
    assert response.status_code == 401


def test_list_suggestions_requires_api_key(client):
    response = client.get("/suggestions?status=pending")
    assert response.status_code == 401


def test_approve_requires_api_key(client):
    response = client.post(f"/suggestions/{uuid4()}/approve")
    assert response.status_code == 401


def test_ingest_with_valid_key_calls_publish(client, valid_headers, mock_publisher):
    response = client.post("/prices/ingest", json=PAYLOAD, headers=valid_headers)
    assert response.status_code == 202
    mock_publisher.publish.assert_awaited_once()


def test_approve_pending_suggestion_updates_status_and_product_price(client, valid_headers):
    suggestion_id, product_id, old_price, new_price = _insert_pending_suggestion()

    status_before, price_before = _load_state(suggestion_id, product_id)
    assert status_before == "pending"
    assert price_before == old_price

    response = client.post(f"/suggestions/{suggestion_id}/approve", headers=valid_headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == str(suggestion_id)
    assert payload["status"] == "approved"

    status_after, price_after = _load_state(suggestion_id, product_id)
    assert status_after == "approved"
    assert price_after == new_price


def test_approve_missing_suggestion_returns_404(client, valid_headers):
    response = client.post(f"/suggestions/{uuid4()}/approve", headers=valid_headers)

    assert response.status_code == 404


def test_approve_non_pending_suggestion_returns_409(client, valid_headers):
    suggestion_id, _, _, _ = _insert_suggestion(status="approved")

    response = client.post(f"/suggestions/{suggestion_id}/approve", headers=valid_headers)

    assert response.status_code == 409


def test_reject_pending_suggestion_updates_status_without_changing_product_price(client, valid_headers):
    suggestion_id, product_id, old_price, _ = _insert_pending_suggestion()

    status_before, price_before = _load_state(suggestion_id, product_id)
    assert status_before == "pending"
    assert price_before == old_price

    response = client.post(f"/suggestions/{suggestion_id}/reject", headers=valid_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"

    status_after, price_after = _load_state(suggestion_id, product_id)
    assert status_after == "rejected"
    assert price_after == old_price
