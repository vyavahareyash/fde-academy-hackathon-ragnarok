import json
import os
import sys

os.environ["LLM_MOCK"] = "1"  # tests run in degraded mode: no network, no model
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import pytest


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    import app as app_module
    return TestClient(app_module.app)


def _load(name):
    return {d["id"]: d for d in map(json.loads, open(os.path.join(ROOT, "scenarios", name)))}


@pytest.fixture(scope="session")
def questions():
    return _load("questions.jsonl")


@pytest.fixture(scope="session")
def keys():
    return _load("key.jsonl")


@pytest.fixture(scope="session")
def kb():
    import kb as kb_module
    return kb_module.get()
