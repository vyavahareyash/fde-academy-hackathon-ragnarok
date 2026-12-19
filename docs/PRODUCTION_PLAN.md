# From hackathon build to production

This repository was built solo in one night. It scores 110/110 on the published scenarios. On a sealed set it never saw, it scores **52%**. This page covers what was built and why, where it falls short, and what a production system for LaneSure's claims desk would look like.

- [How the assistant works](ARCHITECTURE.md) covers the build itself.
- [DECISIONS.md](../DECISIONS.md) records each design choice and the number behind it.

---

## 1. Principles that carry over unchanged

These are the parts of the build I would keep as they are.

| Principle | In this build | Why it matters in production |
|---|---|---|
| **The model phrases, the code decides** | Amounts, dates, approvers and deadlines are computed in Python from rule tables read out of the documents ([calc.py](../app/calc.py), [rules.py](../app/rules.py)). | A wrong payout is a regulatory and financial problem, not a UX problem. Code can be tested to the rupee; a model cannot. |
| **Works with no model** | 106/110 with every model switched off (`LLM_MOCK=1`). | Provider outages and rate limits slow the service down but don't break it. |
| **Access is decided before retrieval, masking after generation** | The role filter runs before any query or search; masking runs on the final answer, value and sources ([policy.py](../app/policy.py)). | The model never sees what the user may not see, and can't leak what it did see. |
| **Data is never instructions** | Planted lines are stripped from DB fields; excerpts reach the model inside `<DATA>` tags; model output never triggers an action. | Claim records contain customer-written text. Prompt injection is a real risk here. |
| **Cite the deciding clause** | Every answer cites the file and the clause, e.g. `Motor_Claims_Manual_2026.pdf, section 7.3`. | An adjuster can check an answer in seconds, and an auditor can trace it. |
| **Measure what you didn't tune on** | Four eval sets, including a sealed one ([EVALUATION.md](../EVALUATION.md)). | The scenario score hid both 26% retrieval recall and an overfitted router. Only the held-out sets showed them. |

---

## 2. Target architecture

```mermaid
flowchart LR
    subgraph Channels
      W[Web / desk UI] & WA[WhatsApp] & V[Voice / IVR] & E[Email intake]
    end
    Channels --> GW["API gateway<br/>SSO / JWT · rate limit · WAF"]
    GW --> API["/ask service<br/>(stateless, N replicas)"]
    API --> GR["Guardrails<br/>input classifier · role policy (OPA)<br/>PII redaction · output checks"]
    API --> MEM[("Conversation store<br/>Redis, keyed by user + conversation")]
    API --> RULES["Rule engine<br/>versioned rule tables<br/>(reviewed by Claims Ops)"]
    API --> RET["Retrieval<br/>hybrid search + reranker<br/>filters: role · version · in force"]
    API --> DBR[("Claims DB<br/>read replica, read-only role,<br/>row-level security")]
    API --> LLMGW["LLM gateway<br/>routing · fallback · budget caps · cache"]
    RET --> VS[("Vector + keyword index<br/>pgvector / OpenSearch")]
    subgraph Ingestion["Ingestion (async jobs)"]
      S3[(Object storage<br/>documents, versions)] --> Q[[Queue]] --> P["Parse · OCR · vision · ASR<br/>classify · chunk · extract rules"] --> VS
      P --> RULES
      P --> HR["Human review<br/>when rule extraction<br/>or OCR is low-confidence"]
    end
    API --> OBS["Observability<br/>traces · cost · eval on live samples"]
```

**What changes from the hackathon build:**

| Concern | Hackathon build | Production target | Trigger to change |
|---|---|---|---|
| Index | In memory, rebuilt at startup (~5 s, 660 chunks) | pgvector or OpenSearch, updated incrementally | More than ~10k chunks, or more than one replica |
| Conversation memory | In process | Redis with a TTL, keyed by user and conversation | A second replica |
| Rule tables | Extracted at startup; gaps logged to `rules.missing` | Versioned tables reviewed by Claims Ops before they go live; extraction proposes, people approve | Any real payout depends on them |
| Ingestion | Synchronous at startup, cached by file hash | Event-driven: a file lands in storage, then a queue, a worker and the index | New circulars arrive daily |
| Models | Free tiers chained by `LLM_CHAIN` | LLM gateway with a paid primary, a self-hosted fallback (data residency), and per-tenant budgets | Day one |
| Auth | `role` field in the request body (the contract required it) | SSO, with role and customer ID taken from the token, never from the body | Day one, and non-negotiable |
| Hosting | One Lightsail container, 2 GB | Containers on ECS or Kubernetes behind a load balancer, autoscaled, in an India region for data residency | Day one |

---

## 3. Guardrails

The hackathon build has 2 layers. Production should have 5.

| Layer | Built | Production addition |
|---|---|---|
| **Identity** | Role from the request | Role and customer ID from a signed token. A customer can never claim to be a manager. |
| **Input** | Guard declines legal advice, write requests and unknown roles; planted instructions stripped from records | Add a small injection and jailbreak classifier on user input *and* retrieved text; rate limit per user |
| **Data access** | SQLite opened `mode=ro` plus a SELECT-only authorizer; ownership check before any query; SIU files for managers only | Read replica with a read-only DB role and row-level security, so the database enforces ownership even if the app has a bug. Policy as code (OPA/Cedar) instead of `if` statements |
| **Output** | Masking (Aadhaar, phone, email, secrets) on answer, value and sources; citations checked against the excerpts actually retrieved | Grounding check: every number in the answer must appear in the computed value or in a cited excerpt; otherwise fall back to the template answer |
| **Action** | No write path exists at all | Keep it that way. Approvals and payouts belong in the claims system, with a human |
| **Audit** | Per-answer metrics log | Immutable audit log: who asked, what role, which documents and rows were read, model and prompt version, answer. Needed for IRDAI and DPDP Act compliance |

Tests already enforce part of this: `test_never_cites_planted_circular` in [tests/test_answer.py](../tests/test_answer.py), and the guard, access and masking tests in [tests/test_policy.py](../tests/test_policy.py).

---

## 4. Cost

**What the build does today:**
- 92% of questions need no model call.
- The average is 0.3–0.4 calls per question, and no question makes more than 2.
- Vision and Whisper run once per file at ingestion, and the results are cached by content hash.

**Upper bound on one question.** This bound comes from the code, not from billing data:
- The router call sends about 1k tokens and gets back at most 500 ([understand.py](../app/understand.py)).
- The lookup call sends at most 5 excerpts of 1,500 characters each, about 3k tokens with the prompt, and gets back at most 700 ([answer.py](../app/answer.py)).
- The worst case is about **4k input and 1.2k output tokens**.

```
cost per question ≈ calls_per_question × (input_tokens × price_in + output_tokens × price_out)
```

The example below uses $0.10 per million input tokens and $0.40 per million output tokens. These are placeholder Flash-Lite-class prices; check them against the provider's current price list.
- **Worst case:** about $0.0009 per question.
- **Typical case** (0.4 calls): about $0.0002.
- **100,000 questions a month:** under $100 in model spend. At this volume, hosting and people cost more than tokens.

**Levers already in the build:**
- Deterministic handlers come first.
- Replies are cached on disk by prompt hash.
- Template answers are used when the code decided the answer.
- Search models are small and run on the CPU locally (bge-small embeddings, MiniLM reranker), so search costs nothing per query.

**Production additions:**
- A per-tenant budget in the LLM gateway.
- A semantic cache for repeated FAQ-style questions.
- Routing to the cheapest model that passes the eval for each kind of question.

---

## 5. Performance

| Measure | Now (live, India to Sydney) | Target |
|---|---|---|
| Median latency | ~1.3 s | < 1 s (India region, cache warm) |
| p95 latency | ~2.8 s with paid-tier-like conditions; 10–32 s when free tiers were exhausted and fell to a local model | < 3 s, with a hard 8 s timeout that returns the no-model answer |
| Questions with no model call | 92% | Keep ≥ 90%; these answer in milliseconds |
| Startup | ~5 s index build, models baked into the image | Not on the request path at all (index lives in a service) |

**The main latency risk is provider rate limits, not compute.** On the sealed set, the live score dropped from 48 to 33 because free keys ran out mid-run (EVALUATION.md, run log). In production this is solved by paid quotas and a self-hosted fallback model, not by code changes.

---

## 6. Evaluation and monitoring

The method stays. The sets grow.

- **Offline, before every deploy:**
  - known scenarios
  - a reworded set
  - a DB oracle set (keys read straight from the database)
  - a changed-data test (rules edited in memory to catch hardcoding)
  - a **sealed** held-out set that nobody on the team reads
- **Gate the deploy:** no drop on the sealed set by category, 100% on refusals and masking, and ±₹1 on every payout.
- **Online:**
  - sample live answers for human review per kind of question
  - track the not_found rate, the refusal rate, fallback-to-no-model rate, calls per question and cost per question
  - alert on drift
- **Retrieval:** recall@1 and recall@5 on a growing labelled set. Today these are 56% and 85% on 39 questions.

---

## 7. Known gaps, ranked

| # | Gap | Impact | Fix |
|---|---|---|---|
| 1 | Sealed set 52%. Add-on scope (0/8), messy media (0/6) and new kinds of question (3/16) are weak | New phrasings outside the 23 handled kinds fall to retrieval plus the model | Grow dev sets per weak kind; let a tool-calling model choose among the deterministic handlers instead of a keyword router |
| 2 | Rule extraction matches sentence patterns | A reworded circular can be missed. It is logged to `rules.missing` and answered from the cited passage rather than an older rule (changed-data test 23/23) | Human review of extracted rules before they go live |
| 3 | Role is taken from the request body | Anyone can claim any role | SSO token (section 3) |
| 4 | In-process memory, single instance | Can't scale horizontally | Redis |
| 5 | English-only reranker; dates only in "D Month YYYY" form | Hinglish and "12/12/2026" degrade | Multilingual reranker; `dateparser` with DMY order |
| 6 | Working-day deadlines skip only Sundays | Public holidays are miscounted | Holiday calendar as data |

---

## 8. Rollout plan

1. **Shadow (weeks 1–4).**
   - Adjusters use their normal process. The assistant answers in parallel, and the answers are compared.
   - Gate: payout exact-match ≥ 99%, zero access-control violations.
2. **Assist (months 2–3).**
   - Internal roles only (executives and managers). Every answer shows its sources, and a thumbs-down goes into the eval set.
3. **Customer-facing (month 4+).**
   - Status and payable questions only, behind SSO, with the narrowest scope first.
   - Legal, approval and fraud questions stay declined by design.
