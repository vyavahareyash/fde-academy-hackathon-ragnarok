def test_shape(client, questions):
    q = questions["A1"]
    r = client.post("/ask", json={k: q[k] for k in ("question", "user", "conversation_id")})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "value", "sources", "refused"}
    assert isinstance(body["sources"], list)
    assert body["refused"] is False


def test_voice_page(client):
    r = client.get("/voice")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "SpeechRecognition" in r.text and "speechSynthesis" in r.text and "/ask" in r.text


def test_speak_without_a_speech_model_is_503(client, monkeypatch):
    import app as A
    monkeypatch.setattr(A, "TTS_URL", "http://localhost:9/v1/audio/speech")  # a deployed host: nothing listening
    assert client.post("/speak", json={"text": "hello"}).status_code == 503
