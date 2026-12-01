"""REST API автотесттері."""


def add(client, name="GitHub", url="https://github.com"):
    return client.post("/targets", json={"name": name, "url": url})


def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "db": "up"}


def test_create_and_get_target(client):
    resp = add(client)
    assert resp.status_code == 201
    target_id = resp.get_json()["id"]
    got = client.get(f"/targets/{target_id}").get_json()
    assert got["url"] == "https://github.com"
    assert got["name"] == "GitHub"


def test_list_targets(client):
    add(client, "A", "https://a.example.com")
    add(client, "B", "https://b.example.com")
    names = [t["name"] for t in client.get("/targets").get_json()]
    assert names == ["A", "B"]


def test_invalid_url_rejected(client):
    resp = add(client, url="ftp://example.com")
    assert resp.status_code == 400
    assert "http" in resp.get_json()["error"]


def test_empty_name_rejected(client):
    assert add(client, name="  ").status_code == 400


def test_duplicate_url_conflict(client):
    add(client)
    assert add(client).status_code == 409


def test_delete_target(client):
    target_id = add(client).get_json()["id"]
    assert client.delete(f"/targets/{target_id}").status_code == 204
    assert client.get(f"/targets/{target_id}").status_code == 404
    assert client.delete(f"/targets/{target_id}").status_code == 404


def test_manual_check_is_saved(client, fake_check):
    target_id = add(client).get_json()["id"]
    resp = client.post(f"/targets/{target_id}/check")
    assert resp.status_code == 200
    assert resp.get_json()["is_up"] is True
    checks = client.get(f"/targets/{target_id}/checks").get_json()
    assert len(checks) == 1
    assert checks[0]["status_code"] == 200


def test_stats_uptime_and_latency(client, fake_check):
    target_id = add(client).get_json()["id"]
    fake_check.extend([
        {"status_code": 200, "latency_ms": 100.0, "is_up": True, "error": None},
        {"status_code": 200, "latency_ms": 200.0, "is_up": True, "error": None},
        {"status_code": None, "latency_ms": None, "is_up": False, "error": "ConnectTimeout"},
    ])
    for _ in range(3):
        client.post(f"/targets/{target_id}/check")
    stat = client.get("/stats").get_json()[0]
    assert stat["checks"] == 3
    assert stat["uptime_percent"] == 66.67
    assert stat["avg_latency_ms"] == 150.0


def test_delete_cascades_checks(client, fake_check):
    target_id = add(client).get_json()["id"]
    client.post(f"/targets/{target_id}/check")
    client.delete(f"/targets/{target_id}")
    assert client.get(f"/targets/{target_id}/checks").get_json() == []
