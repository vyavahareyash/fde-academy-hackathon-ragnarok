"""One function, chat(): tries each model in LLM_CHAIN in turn. An exception, an empty reply or (in JSON mode)
an unparseable reply counts as a failure and falls through to the next model. Returns None when all fail,
so callers switch to degraded mode. Replies are cached on disk by prompt hash."""
import contextvars
import hashlib
import json
import os
import re

import config

# network calls made while answering the current request (cache hits cost nothing); reset per request
CALLS = contextvars.ContextVar("llm_calls", default=0)


def models():
    # base_url|model|KEY_ENV_NAME, comma-separated
    return [tuple(m.strip().split("|")) for m in os.environ.get("LLM_CHAIN", "").split(",") if m.count("|") == 2]


def _clean_json(text):
    """Return the JSON object in text as a string, or None. Models sometimes wrap it in ``` fences."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        json.loads(m.group(0))
        return m.group(0)
    except ValueError:
        return None


def _call(entry, system, user, json_mode, max_tokens):
    from openai import OpenAI

    base_url, model, key_env = entry
    key = os.environ.get(key_env, "") if key_env != "NONE" else "none"
    if not key:
        raise RuntimeError(f"{key_env} is empty")
    kwargs = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if "gpt-oss" in model:
        # gpt-oss spends max_tokens on reasoning first; low effort is what made baseline replies empty
        kwargs["extra_body"] = {"reasoning_effort": "low"}
    if model.startswith("qwen3"):
        user += "\n/no_think"  # qwen3 thinks by default and runs past the timeout
    local = "localhost" in base_url or "127.0.0.1" in base_url
    client = OpenAI(base_url=base_url, api_key=key, timeout=60 if local else 25, max_retries=0)
    out = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_tokens=max_tokens,
        temperature=0,
        **kwargs,
    )
    return re.sub(r"<think>.*?</think>\s*", "", out.choices[0].message.content or "", flags=re.S)


def chat(system, user, json_mode=False, max_tokens=600):
    if os.environ.get("LLM_MOCK"):
        return None
    use_cache = not os.environ.get("LLM_NOCACHE")
    for entry in models():
        h = hashlib.sha256(json.dumps([entry[1], system, user, json_mode]).encode()).hexdigest()
        path = os.path.join(config.CACHE_DIR, "llm", h + ".txt")
        if use_cache and os.path.exists(path):
            return open(path, encoding="utf-8").read()
        try:
            CALLS.set(CALLS.get() + 1)
            reply = _call(entry, system, user, json_mode, max_tokens)
        except Exception as e:  # rate limit, timeout, bad model id: try the next one
            print(f"llm: {entry[1]} failed: {type(e).__name__}")
            continue
        reply = _clean_json(reply) if json_mode else (reply or "").strip()
        if not reply:
            print(f"llm: {entry[1]} gave an empty or invalid reply")
            continue
        if use_cache:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w", encoding="utf-8").write(reply)
        return reply
    return None
