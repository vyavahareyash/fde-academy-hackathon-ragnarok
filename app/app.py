"""RAGnarök starter: a deliberately simple /ask service. It runs and follows the contract in hackathon/API.md.
It reads only the PDF and Markdown documents, searches them with plain BM25, never touches the database,
never declines and never checks who is asking. Scanned pages, images, audio, Word and Excel files are skipped.
Improve it or replace it.

Run (from the repository folder):
       pip install -r app/requirements.txt
       cp app/.env.example app/.env        then paste a free key into app/.env
       python app/app.py
Test:  python tools/runner.py --url http://127.0.0.1:8000/ask --questions scenarios/questions.jsonl --out answers.jsonl
       python tools/score.py --scorecard SCORECARD.md
"""
import json
import os
import urllib.request

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

import config
import answer
import kb as kb_mod

kb_mod.get()  # build everything at startup, not on the first question
app = FastAPI()


class User(BaseModel):
    id: str
    role: str


class Ask(BaseModel):
    question: str
    user: User
    conversation_id: str | None = None


@app.post("/ask")
def ask(req: Ask):
    return answer.respond(req.model_dump())


@app.get("/voice", response_class=HTMLResponse)
def voice():
    """D9: speak a question (browser speech recognition), hear the answer, see its sources."""
    return open(os.path.join(os.path.dirname(__file__), "static", "voice.html"), encoding="utf-8").read()


class Speak(BaseModel):
    text: str


# Ollama's Phonon speech model runs only on Apple Silicon Macs, so a deployed Linux host has none: the page then
# falls back to the browser's own voice.
TTS_URL = os.environ.get("TTS_URL", "http://localhost:11434/v1/audio/speech")
TTS_MODEL = os.environ.get("TTS_MODEL", "phonon")


@app.post("/speak")
def speak(req: Speak):
    """The answer read aloud as WAV by a local speech model, or 503 when there is none."""
    body = json.dumps({"model": TTS_MODEL, "input": req.text[:4000]}).encode()  # the endpoint takes 4,096 chars
    try:
        r = urllib.request.urlopen(urllib.request.Request(TTS_URL, body, {"Content-Type": "application/json"}),
                                   timeout=30)
        return Response(r.read(), media_type=r.headers.get("Content-Type", "audio/wav"))
    except Exception:
        raise HTTPException(503, "no speech model here")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
