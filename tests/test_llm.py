import llm


def _fake(replies, monkeypatch):
    calls = []

    def one(entry, system, user, json_mode, max_tokens):
        model = entry[1]
        calls.append(model)
        r = replies[model]
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm, "_call", one)
    monkeypatch.setattr(llm, "models", lambda: [("u", m, "NONE") for m in replies])
    monkeypatch.delenv("LLM_MOCK", raising=False)
    monkeypatch.setenv("LLM_NOCACHE", "1")
    return calls


def test_empty_reply_falls_through(monkeypatch):
    calls = _fake({"a": "  ", "b": "ok"}, monkeypatch)
    assert llm.chat("s", "u") == "ok"
    assert calls == ["a", "b"]


def test_bad_json_falls_through(monkeypatch):
    _fake({"a": "not json", "b": '{"x": 1}'}, monkeypatch)
    assert llm.chat("s", "u", json_mode=True) == '{"x": 1}'


def test_all_fail_returns_none(monkeypatch):
    _fake({"a": RuntimeError("429"), "b": ""}, monkeypatch)
    assert llm.chat("s", "u") is None


def test_mock_returns_none():
    assert llm.chat("s", "u") is None  # LLM_MOCK=1 from conftest
