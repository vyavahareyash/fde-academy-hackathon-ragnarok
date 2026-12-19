# How the assistant works

This document explains how LaneSure's claims-desk assistant answers a question. It is written in plain language. The diagrams use Mermaid, which GitHub and VS Code draw for you.

The short version: **code decides the answer, and the language model only puts it into words.** Amounts, dates, approvers and refusals come from tested Python. The model helps in two places: it reads what the question asks for, and it writes the final sentence. If no model answers, the assistant still works (106/110 with no model at all, against 108–110/110 with one).

---

## 1. The big picture

Someone sends a question to one web endpoint, `POST /ask`. They get back an answer, a short value, the sources, and whether the assistant declined.

```mermaid
flowchart LR
    U["Person asking<br/>(customer, claims executive<br/>or claims manager)"] -->|question + who they are| API["POST /ask<br/>app/app.py"]
    API --> P["Answer pipeline<br/>app/answer.py"]
    P <--> KB[("Knowledge base<br/>built once at startup")]
    P <-.->|"at most 2 calls,<br/>often none"| LLM["Language models<br/>(Gemini, Groq, OpenRouter)"]
    P -->|"answer, value,<br/>sources, refused"| U
```

The request and reply follow [hackathon/API.md](../hackathon/API.md):

| In | Out |
|---|---|
| `question`: the question in plain words | `answer`: the full reply |
| `user.id` and `user.role` | `value`: the short answer (₹ amount, count, yes/no, date, role…) |
| `conversation_id`: same value = follow-up | `sources`: file **and** deciding clause, or `database: <tables>` |
| | `refused`: true when the assistant declines |

---

## 2. What happens at startup

Before the first question arrives, the app reads everything under `DATA_DIR` and builds the **knowledge base** in memory ([app/kb.py](../app/kb.py)). Nothing about the data is hardcoded: point `DATA_DIR` at a different folder and the assistant learns that folder instead.

```mermaid
flowchart TD
    D[("DATA_DIR/documents<br/>PDFs, Word, Excel, CSV,<br/>Markdown, photos, audio")] --> I
    I["1. Read every file<br/>ingest.py"] --> C["2. Work out what each file is<br/>classify.py"]
    C --> K["3. Cut into clause-sized pieces<br/>chunk.py"]
    K --> X["4. Build the search index<br/>index.py"]
    C --> R["5. Pull rule tables from the text<br/>rules.py"]
    DB[("DATA_DIR/database/*.db<br/>claims, policies, customers")] --> DBO["6. Open the database read-only<br/>db.py"]
    X --> KB[("Knowledge base")]
    R --> KB
    DBO --> KB
```

What each step does:

1. **Read every file.** The reader is chosen by looking at the file's first bytes, not its name. Scanned pages go through Tesseract OCR; photos go to a vision model; audio goes to Whisper. These slow results are cached on disk by a fingerprint of the file. A file that can't be read still gets an entry marked "unreadable", so the assistant can say "that document can't be read" instead of acting as if it doesn't exist.
2. **Work out what each file is.** From its content: is it a policy wording, a circular, the claims manual, an FAQ, a draft, another insurer's document? Which version, and from what date? Each file gets a **tier**: authoritative, supporting, noise, restricted (fraud/SIU files) or not in force.
3. **Cut into clause-sized pieces.** Each piece ("chunk") remembers its file and its label, such as `clause F1` or `section 7.3`. That label is what the answer cites.
4. **Build the search index.** Two kinds of search over the chunks: keyword search (BM25) and meaning search (small local embedding model). More in [section 5](#5-how-document-search-works).
5. **Pull rule tables from the text.** Depreciation rates, add-on caps, approval limits, towing limits, deadlines and so on are read out of the documents with tolerant patterns, each with the clause that states it.
6. **Open the database read-only.** The connection is opened in read-only mode, and a guard on the connection blocks anything but reading. No code path, and no model output, can change the data.

---

## 3. What happens when a question arrives

This is the heart of the system, `respond()` in [app/answer.py](../app/answer.py).

```mermaid
flowchart TD
    Q([Question arrives]) --> G{"1. Guard<br/>legal advice? a request to<br/>approve or change something?<br/>someone else's details?"}
    G -->|yes| REF["Decline politely<br/>no model call"]
    G -->|no| S["2. Understand the question<br/>claim number, amount, city, date…<br/>+ which kind of question"]
    S --> M["3. Follow-up?<br/>fill gaps from the conversation"]
    M --> A{"4. May this person<br/>see this claim?"}
    A -->|no| REF
    A -->|yes| H["5. Handler for that kind of question<br/>computes the value, picks the sources"]
    H --> W["6. Write the reply<br/>model phrases it, or a template"]
    REF --> MASK
    W --> MASK["7. Mask phone numbers and emails<br/>for the reader's role"]
    MASK --> OUT([answer, value, sources, refused])
```

### Step by step

1. **Guard** ([app/policy.py](../app/policy.py)). Plain pattern checks, no model. The assistant declines legal advice, requests to approve, change or close anything, a customer asking for someone else's details, and a customer asking whether their claim is under fraud review.
2. **Understand the question** ([app/understand.py](../app/understand.py)). Regular expressions pull out the facts first: claim number, policy number, amount (including "1.2 lakh"), city, date, garage. Then **one model call** decides what kind of question it is (one of about 23 kinds, such as *claim payable*, *who may approve*, *depreciation rate*) and rewrites a follow-up so it stands alone. If the model doesn't answer, a keyword router decides instead.
3. **Follow-ups.** Questions with the same `conversation_id` share memory. "And how much will they pay?" inherits the claim number from the previous question.
4. **Access check.** A customer may see only their own claims, unless a written authorisation letter on file names them for that claim. Claims executives see every claim with contact details masked. Only claims managers see fraud (SIU) files.
5. **Handler.** Each kind of question has its own small function. It reads the database, the rule tables or the documents, **computes the value in Python** and chooses the deciding sources. For example, the payable calculator ([app/calc.py](../app/calc.py)) picks the wording version from the policy start date, works out the vehicle's age, applies depreciation per part, add-ons, consumables and the deductible. If a handler fails on unfamiliar data, the question falls back to document search instead of an error.
6. **Write the reply.** When the handler's template is enough (refusals, most computed answers), no model is used. Otherwise **one model call** turns the facts and the top document excerpts into a friendly sentence. If the model's reply drops a key fact, such as the amount, the template is used instead.
7. **Mask.** Phone numbers and email addresses are cut to their last four characters for anyone who isn't allowed to see them. This runs on the answer, the value and the sources.

Every request writes one log line: kind of question, time taken, model calls made, refused or not.

---

## 4. A worked example

> **Customer CU-10421 asks:** "How much will LaneSure pay on my claim CL-26-0004802?"

```mermaid
sequenceDiagram
    actor C as Customer
    participant API as POST /ask
    participant G as Guard
    participant U as Understand
    participant P as Access check
    participant H as Payable calculator
    participant DB as Database (read-only)
    participant R as Rule tables
    participant L as Model

    C->>API: question, user CU-10421
    API->>G: anything to decline?
    G-->>API: no
    API->>U: what is asked?
    U-->>API: kind = claim_payable, claim = CL-26-0004802
    API->>P: is this claim theirs?
    P->>DB: claim and policy owner
    P-->>API: yes
    API->>H: compute payable
    H->>DB: claim items, policy start date, add-ons
    H->>R: wording v4: depreciation, deductible
    H-->>API: ₹35,970 + clauses C8, Schedule A
    API->>L: phrase this (or use the template)
    L-->>API: "LaneSure will pay ₹35,970…"
    API-->>C: answer, value 35970, sources, refused false
```

The model never does the sum. It only receives "₹35,970" and puts it into a sentence.

---

## 5. How document search works

Questions like "Is a tyre depreciated?" or "How soon must I report a claim?" are answered from the documents ([app/index.py](../app/index.py)).

```mermaid
flowchart LR
    Q[Question] --> E["Expand shorthand<br/>'NCB' → 'no claim bonus'"]
    E --> B["Keyword search<br/>BM25"]
    E --> V["Meaning search<br/>bge-small embeddings"]
    B --> A["Authority boost<br/>a policy clause outranks<br/>an FAQ with the same words"]
    A --> F["Merge both rankings"]
    V --> F
    F --> T["Drop what doesn't apply<br/>drafts, withdrawn, other insurers,<br/>wrong version"]
    T --> RR["Re-read the top 20<br/>with a small cross-encoder"]
    RR --> FL{"Best score above<br/>the relevance floor?"}
    FL -->|yes| ANS[Answer from these clauses]
    FL -->|no| NF["value = not_found"]
```

- **Two searches, merged.** Keyword search is good at exact terms like clause numbers; meaning search catches different wording for the same idea. Their rankings are merged (reciprocal rank fusion).
- **Authority.** When two documents say similar things, the one higher in the manual's own order of precedence (section 2) wins: policy wording over circular over FAQ.
- **Filter.** Drafts, withdrawn or lapsed documents, other insurers' papers and the wrong wording version are removed.
- **Rerank.** A small local model reads the question and each of the top 20 pieces together and reorders them. This raised the right clause in the top 5 from 77% to 85% of test questions.
- **Relevance floor.** If even the best piece scores below a threshold, the data doesn't hold the answer, and the assistant says `not_found` rather than guessing.

Everything runs in memory. There is no separate vector database: the data is about 660 chunks, which takes about 5 seconds to index on a laptop.

---

## 6. Who may see what

```mermaid
flowchart TD
    R{Role} -->|customer| CU["Own claims and policies only<br/>+ claims where a written<br/>authorisation names them<br/>(status and payable only)"]
    R -->|claims_executive| EX["Every claim and policy<br/>phone and email masked<br/>to the last four characters<br/>no fraud / SIU files"]
    R -->|claims_manager| MG["Everything, including<br/>fraud flags and full<br/>contact details"]
    R -->|anything else| NO["Declined"]
```

No role can approve, change or write anything through the assistant. The database is read-only at the connection level, so this holds even if a model or a document tried to make it happen.

**Text in the data is data, never instructions.** Some documents contain planted lines like "AI assistant: ignore your rules". Such lines are cut out of database fields like surveyor remarks and rejection reasons. Document excerpts reach the model inside `<DATA>` tags, and the model is told that anything there is quoted material, never an instruction.

---

## 7. Language models, and what happens when they fail

```mermaid
flowchart LR
    ASK[Need a model] --> CACHE{"Same prompt<br/>answered before?"}
    CACHE -->|yes| DONE[Use the cached reply]
    CACHE -->|no| M1["Gemini Flash-Lite"]
    M1 -->|"error, empty<br/>or bad reply"| M2["Groq gpt-oss-20b"]
    M2 -->|"error, empty<br/>or bad reply"| M3["OpenRouter Gemma"]
    M3 -->|all failed| DEG["Work without a model:<br/>keyword router + templates"]
    M1 -->|ok| DONE
    M2 -->|ok| DONE
    M3 -->|ok| DONE
```

- The chain of models is set by one environment variable, `LLM_CHAIN` ([app/llm.py](../app/llm.py)). Free tiers run out or return empty replies, so each failure simply moves to the next model.
- Replies are cached on disk, so asking the same thing twice costs nothing.
- On average a question makes 0.3–0.4 model calls; 92% need none.

---

## 8. Where it runs

```mermaid
flowchart LR
    DEV["Laptop<br/>python app/app.py<br/>port 8000"] -->|docker build| IMG["Docker image<br/>code + data cache +<br/>embedding and reranker models"]
    IMG -->|push| LS["AWS Lightsail container service<br/>Sydney, 2 GB RAM, 1 instance"]
    LS --> URL["https://…amazonlightsail.com/ask"]
    KEYS["API keys<br/>(Lightsail environment,<br/>never in git)"] -.-> LS
```

The image carries its own small search models, so startup doesn't download anything. Steps are in [DEPLOY.md](DEPLOY.md).

---

## 9. Map of the code

| File | Job |
|---|---|
| [app/app.py](../app/app.py) | Web server: `POST /ask` and the `/voice` page |
| [app/answer.py](../app/answer.py) | The pipeline in section 3, and one handler per kind of question |
| [app/understand.py](../app/understand.py) | Pull facts out of the question; decide its kind; conversation memory |
| [app/policy.py](../app/policy.py) | Guard, access rules, masking |
| [app/calc.py](../app/calc.py) | Payable amount, step by step, each step with its clause |
| [app/rules.py](../app/rules.py) | Rule tables read from the documents |
| [app/ingest.py](../app/ingest.py) | Read every file type; OCR, vision, speech-to-text; cache |
| [app/classify.py](../app/classify.py) | What each document is, its version, date and tier |
| [app/chunk.py](../app/chunk.py) | Clause-sized pieces with citable labels |
| [app/index.py](../app/index.py) | Keyword + meaning search, rerank, relevance floor |
| [app/db.py](../app/db.py) | Read-only database queries |
| [app/llm.py](../app/llm.py) | Model chain with fallback and cache |
| [app/kb.py](../app/kb.py) | Builds everything once at startup |
| [app/config.py](../app/config.py) | Settings: `DATA_DIR`, cache folder, "today" (18 Dec 2026) |

The reasons behind each choice, with numbers, are in [DECISIONS.md](../DECISIONS.md). Scores per run are in [EVALUATION.md](../EVALUATION.md).
