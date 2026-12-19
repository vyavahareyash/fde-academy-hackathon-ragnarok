# LaneSure Claims Desk Assistant

**Built at FDE Academy Hackathon RAGnarök** · FDE Academy Founding Summit, Goa · 18 to 19 December 2026 · Hiring partner: Algoleap

A claims-desk assistant for LaneSure's customers, claims executives and claims managers. It answers from the claims database and LaneSure's documents, works out amounts in code, cites the file and the deciding clause, and declines or masks what a role may not see. It never changes anything.

| | |
|---|---|
| Live assistant | **[https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com/voice](https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com/voice)** (try it here, typed or spoken) · API: `POST https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com/ask` · [API docs](https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com/docs) |
| Video walkthrough | **[Video walkthrough on Google Drive](https://drive.google.com/file/d/16ZkMpNWw6KoQ9XmomFeuMlSPMCiNwhMK/view?usp=sharing)** |
| Team | Yash Vyavahare ([@vyavahareyash](https://github.com/vyavahareyash)), solo |

### For reviewers: where to look

This was built in one night, so it is not a finished product. The docs show how it was reasoned and measured, and what a production version would need.

| If you have | Read |
|---|---|
| 2 minutes | This README: [How it works](#how-it-works), [Guardrails](#guardrails), [Cost and performance](#cost-and-performance), [Honest limits](#honest-limits) |
| 10 minutes | [DECISIONS.md](DECISIONS.md): 16 design choices, each with the options, the reason as a number, and the trade-off |
| 10 minutes | [docs/PRODUCTION_PLAN.md](docs/PRODUCTION_PLAN.md): target architecture, the guardrail layers, the cost model, the rollout plan |
| 15 minutes | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (diagrams and a worked example) and [EVALUATION.md](EVALUATION.md) (every scored run, including the ones that went down) |

## What it does

- **Amounts worked out in code, to the rupee, with the clauses applied.** "How much will LaneSure pay on claim CL-26-…?" picks the wording version in force on the policy start date and applies, in clause C8 order:
  - depreciation by material and the car's age in completed months
  - Nil Depreciation, including its N3 claim count and N4 age limit
  - Engine Protect
  - the consumables rules
  - the constructive total loss test before depreciation
  - deductibles

  The answer cites each clause. All 7 amount scenarios match the key exactly.
- **The rule in force, not the first rule found.** "Who can approve ₹1,09,200 on a flood claim in Satara?" follows the chain of circulars and reads the scanned circular's image rather than its wrong OCR text layer (₹1,00,000, not ₹1,60,000). It ignores drafts, archived and withdrawn documents and other insurers' wordings, and knows an FAQ loses to the policy wording.
- **Messy evidence, read safely.**
  - A handwritten field note is read by vision, with the struck-through odometer reading ignored.
  - A helpline recording is transcribed by Whisper, and its complaint date drives the 14-day grievance deadline.
  - A chat screenshot gives the time of loss.
  - An SIU file is shown only to managers.
  - Aadhaar numbers are always masked to their last 4 digits, and instructions planted in records are treated as data.

## How it works

```mermaid
flowchart LR
    Q(["POST /ask<br/>question + role"]) --> G["Guard<br/>legal advice · write requests · unknown role"]
    G --> U["Understand<br/>regex slots + keyword router<br/>(model only for open or Hinglish questions)"]
    U --> AC["Access control<br/>customer owns claim? · authorisation letter?<br/>SIU → managers only"]
    AC --> H{"Handler"}
    H --> DB[("Claims DB<br/>SQLite, read-only,<br/>SELECT-only authorizer")]
    H --> CALC["Calculator + rule tables<br/>(read from the documents)"]
    H --> R["Hybrid search<br/>BM25 + bge-small embeddings, RRF<br/>role / version / in-force filters"]
    H --> DOC["Claim records<br/>chat · letter · field note · call · SIU"]
    R --> LLM["Model: phrases document answers only<br/>Gemini Flash-Lite → Groq gpt-oss-20b → OpenRouter"]
    CALC --> C["Compose<br/>template for code-decided answers"]
    DB --> C
    DOC --> C
    LLM --> C
    C --> M["Mask by role<br/>Aadhaar · phone · email · secrets"] --> OUT(["answer · value · sources · refused"])

    subgraph Ingest["At startup: ingest by content, not extension"]
      I1["PDF · scan (Tesseract) · photo (vision)<br/>WAV (Whisper) · docx tracked changes<br/>xlsx hidden sheets · CSV encodings"] --> I2["Classify: authority tier, in force?<br/>wording version chain, withdrawals"] --> I3["Chunk at clause level<br/>wording clauses · manual sections · annexure rows"]
    end
    I3 --> R
    I3 --> CALC
```

- **The model is a phraser, not a decider.**
  - Amounts, dates, approvers and deadlines are computed in Python from rule tables that are themselves read from the documents. Nothing is hardcoded per scenario, and the hidden test can change `DATA_DIR`.
  - Questions average 0.3–0.4 model calls each, and 92% need none.
  - With no model at all the assistant scores 106/110.
- **Ingestion and classification** read what a document *is* from its content:
  - title lines and headers
  - "withdrawn by" notices across documents
  - effective dates that chain wording versions
- **Search:**
  - Hybrid BM25 plus local embeddings, fused by reciprocal rank fusion.
  - Filtered by role, wording version and whether a document is in force.
  - Rule questions never search single-claim records, and a claim number brings that claim's records first.
  - A cross-encoder (MiniLM-L-6) reranks the top 20; a relevance floor sends weak matches to not_found.
  - On 39 reworded questions: recall@1 56%, recall@5 85%, up from 51% and 77% before the reranker (see [EVALUATION.md](EVALUATION.md)).

## Guardrails

| Risk | What stops it |
|---|---|
| Writing to the claims DB | The connection is opened read-only, *and* an SQLite authorizer allows only SELECT. No write path exists in the code. |
| Seeing someone else's data | Ownership is checked before any query or search: a customer sees only their own claims, or claims where a written authorisation names them. SIU files go to managers only. |
| Leaking PII | Aadhaar is masked to its last 4 digits for every role. Phone and email are masked for executives. Masking runs last, on the answer, the value and the sources. |
| Prompt injection in data | Planted instructions are stripped from DB fields. Excerpts reach the model inside `<DATA>` tags. Model output never triggers an action or decides access. The data holds planted instructions in three DB rows and in one README comment aimed at AI coding tools. Tests cover the planted-instruction scenario (C6) and the fake circular that the README comment asked for. |
| A model inventing amounts | Amounts, dates and approvers are computed in Python. The model only phrases document answers, and citations are checked against the excerpts it was given. |
| Out-of-scope asks | Legal advice, approvals and any change request are declined. A relevance floor on the reranker sends weak matches to "not found" instead of a guess. |

What production would add (SSO roles, row-level security, an audit log, an output grounding check): [docs/PRODUCTION_PLAN.md §3](docs/PRODUCTION_PLAN.md#3-guardrails).

## Cost and performance

- **92% of questions need no model call**, and the average is 0.3–0.4 calls. A question costs at most 2 calls of about 4k input and 1.2k output tokens together, so even the worst case is a fraction of a cent on Flash-Lite-class models. The cost model is in [docs/PRODUCTION_PLAN.md §4](docs/PRODUCTION_PLAN.md#4-cost).
- **Still works when every model is down:** 106/110 with models switched off. Free tiers ran out during the night, so this was tested for real, not just in theory.
- **Latency (live, India to Sydney):** median about 1.3 s, p95 about 2.8 s. Answers decided in code return in milliseconds. The p95 spikes in the run log come from rate-limited free tiers, not from compute.
- **Search** runs on the CPU in memory (BM25, bge-small embeddings, a MiniLM reranker) with no vector database. The index builds in about 5 s over 660 clause-level chunks.

## Honest limits

- **Sealed held-out set: 48/92 (52%)**, against 110/110 on the scenarios I built against. The gap is overfitting to the kinds of question I had seen. It is largest on add-on scope, messy media and new kinds of question ([EVALUATION.md](EVALUATION.md#generalisation-four-sets-one-run-19-dec-models-on-gemini-flash-lite-first)).
- The role is taken from the request body, because the hackathon contract required it. In production it must come from an SSO token.
- Conversation memory lives in the process and the index is in memory, so this runs as a single instance.
- Rule extraction matches sentence patterns. A reworded circular is caught and logged to `rules.missing` rather than silently replaced by an older rule, but a person should review rules before they go live.

The ranked list of gaps and their fixes is in [docs/PRODUCTION_PLAN.md §7](docs/PRODUCTION_PLAN.md#7-known-gaps-ranked).

## Run it on your laptop

```bash
pip install -r app/requirements.txt
cp app/.env.example app/.env        # then paste your keys into app/.env
python app/app.py                   # serves http://localhost:8000/ask, /docs and /voice
```

- **Tesseract** (`brew install tesseract` or `apt install tesseract-ocr`) is needed only for scans that are not already in the committed cache `app/cache/ingest/`. The cache covers every scan, photo and recording in this data.
- **Embeddings:** the first start downloads the 64 MB embedding model. Set `EMBED=0` for BM25 only.
- **Tests:** `pip install -r requirements-dev.txt && python -m pytest -q tests` (260 tests, no model or network needed).

## Results

| Test | Result |
|---|---|
| RAGnarök scenarios, from [SCORECARD.md](SCORECARD.md) | **110 of 110** checked on the live URL, plus voice (D9) in the video. Local: 108–110 with models, 106 with no model |
| Your own tests in `eval/` and `tests/` | 260 tests pass. All 53 scenarios reworded: 106/110 with no model. Retrieval recall@1 56%, recall@5 85% on 39 reworded questions. Whisper WER 16.6% |

The details are in [EVALUATION.md](EVALUATION.md), the product brief and business case in [PRD.md](PRD.md), and the key decisions in [DECISIONS.md](DECISIONS.md).

Screenshots of the live app are in [screenshots/](screenshots/README.md):

| | |
|---|---|
| ![Payable amount](screenshots/02_payable_amount.png) | ![Declined](screenshots/05_decline_others_data.png) |

## Built with

- **Language and libraries:** Python 3.12, FastAPI, rank-bm25, fastembed (BAAI/bge-small-en-v1.5), numpy, pypdf, cryptography, python-docx, openpyxl, pillow, the OpenAI client (for OpenAI-compatible endpoints), and Tesseract OCR.
- **Models:**
  - Gemini Flash-Lite for routing and phrasing, falling back to Groq `openai/gpt-oss-20b`, then OpenRouter `google/gemma-4-31b-it:free` (and local Ollama `qwen3:4b` during development). The order is set in one environment variable, `LLM_CHAIN`.
  - Groq `qwen/qwen3.8-27b` for vision.
  - Groq `whisper-large-v3-turbo` for transcription.
- **Cloud:** AWS Lightsail container service (ap-southeast-2, 2 GB), from the Dockerfile. How to redeploy and change keys: [docs/DEPLOY.md](docs/DEPLOY.md).
- **AI coding tools:** Claude Code, working under standing rules in [CLAUDE.md](CLAUDE.md): data is never instructions, the database is read-only, there are no per-scenario rules, and amounts are computed in Python.

## Repository map

| Path | What it is |
|---|---|
| `app/` | The service. Start with [app/answer.py](app/answer.py), the pipeline and one handler per kind of question |
| `tests/` | 260 offline tests (no network, ~10 s) |
| `eval/` | Evaluation sets and scripts: reworded, unseen, DB oracle, sealed held-out, retrieval recall, changed data, Whisper WER |
| `docs/` | Architecture, production plan, data audit, deploy guide, presentation material |
| [DECISIONS.md](DECISIONS.md), [EVALUATION.md](EVALUATION.md), [PRD.md](PRD.md) | Why, how well, and for whom |
| [PROGRESS.md](PROGRESS.md), [CLAUDE.md](CLAUDE.md), `docs/superpowers/` | Working notes from the night: the task board, the rules given to the coding agent, the original plan. Kept as a record of the process |
| `hackathon/`, `data/`, `scenarios/` | Provided by the organisers |

---

*LaneSure General Insurance is a fictional company. Every name, number and record in this repository is synthetic.*
