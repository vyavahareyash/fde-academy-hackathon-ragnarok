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
import os

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
