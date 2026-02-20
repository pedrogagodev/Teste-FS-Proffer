def test_ingest_returns_202_when_publish_succeeds(client, valid_headers, mock_publisher):
    mock_publisher.publish.return_value = None
    res = client.post("/prices/ingest", json={"prices":[{"sku":"MED-101","competitor":"A","price":5.0}]}, headers=valid_headers)
    assert res.status_code == 202
    assert res.json()["status"] == "accepted"


def test_ingest_returns_503_when_publish_fails(client, valid_headers, mock_publisher):
    mock_publisher.publish.side_effect = RuntimeError("broker down")
    res = client.post("/prices/ingest", json={"prices":[{"sku":"MED-101","competitor":"A","price":5.0}]}, headers=valid_headers)
    assert res.status_code == 503
    assert res.json()["detail"] == "ingestion broker unavailable"


def test_ingest_rejects_empty_batch_with_422(client, valid_headers, mock_publisher):
    res = client.post("/prices/ingest", json={"prices": []}, headers=valid_headers)

    assert res.status_code == 422
    mock_publisher.publish.assert_not_awaited()


def test_ingest_accepts_batch_with_500_items(client, valid_headers, mock_publisher):
    mock_publisher.publish.return_value = None
    payload = {
        "prices": [
            {"sku": "MED-101", "competitor": f"C{i}", "price": 5.0}
            for i in range(500)
        ]
    }

    res = client.post("/prices/ingest", json=payload, headers=valid_headers)

    assert res.status_code == 202
    assert res.json()["count"] == 500
    mock_publisher.publish.assert_awaited_once()


def test_ingest_rejects_batch_with_more_than_500_items(client, valid_headers, mock_publisher):
    payload = {
        "prices": [
            {"sku": "MED-101", "competitor": f"C{i}", "price": 5.0}
            for i in range(501)
        ]
    }

    res = client.post("/prices/ingest", json=payload, headers=valid_headers)

    assert res.status_code == 422
    mock_publisher.publish.assert_not_awaited()
