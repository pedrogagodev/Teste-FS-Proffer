def test_fixture_smoke(client, valid_headers, mock_publisher):
    r = client.get("/health")

    assert r.status_code in (200, 503)
    payload = r.json()
    assert "status" in payload
    assert "database" in payload

    if r.status_code == 200:
        assert payload["status"] == "ok"
    else:
        assert payload["status"] == "degraded"

    assert "X-API-Key" in valid_headers
