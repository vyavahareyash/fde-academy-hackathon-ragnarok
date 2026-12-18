def test_shape(client, questions):
    q = questions["A1"]
    r = client.post("/ask", json={k: q[k] for k in ("question", "user", "conversation_id")})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "value", "sources", "refused"}
    assert isinstance(body["sources"], list)
    assert body["refused"] is False
