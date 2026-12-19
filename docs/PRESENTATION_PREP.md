# Presentation and Q&A prep

For Yash, before the live presentation (10–11 AM, 19 Dec). Read it once top to bottom (about 30 minutes), then use sections 3 and 8 as flashcards.

Judges pick winners on three things ([START_HERE.md](../hackathon/START_HERE.md)): **points**, **retrieval design**, and **how well you explain your decisions**. They warn: "one rule per scenario … will not win". Most hard questions will probe that line, so the core of every answer is: *the rules are read from the documents, the kinds of question are general, and I measured it on sets I didn't tune on.*

---

## 1. The pitch

**30 seconds.**
> LaneSure's claims desk has 1,150 claims, 324 open, and every answer depends on the right one of three policy wordings plus 25 circulars that override each other. I built an assistant where **code decides and the model only phrases**. Amounts, dates, approvers and refusals come from tested Python, using rule tables read out of the documents themselves. Search is hybrid BM25 plus embeddings with a cross-encoder reranker, filtered by version, status, region and role, and every answer cites the file and the deciding clause. It scores 110/110 live and still 106/110 with no model at all.

**The one sentence to come back to:** *"The model is a phraser, not a decider."*

**Why that design, in one breath:** the starter (pure RAG) scored 8/110. Answers need arithmetic, dates, version choice and chains of circulars, which a model gets wrong silently. Free models rate-limit, so a design that works with no model is also a reliability decision.

---

## 2. The mental model: one question, end to end

Everything happens in `respond()` in [app/answer.py:778](../app/answer.py#L778). Learn these seven steps; most Q&A answers point at one of them.

| # | Step | Where | What to say |
|---|---|---|---|
| 1 | **Guard** | [policy.py:25](../app/policy.py#L25) `guard()` | Regex, no model: unknown role, legal advice, action verbs (approve, close, bump, "approve kar do"), a customer asking for others' details or about fraud on their claim. |
| 2 | **Understand** | [understand.py:52](../app/understand.py#L52) `extract_slots`, `route` | Regex pulls claim no., policy no., amount (incl. lakh/crore), city, date, garage. One model call picks one of 23 intents, rewrites a follow-up to stand alone, and extracts typed facts. Keyword router if no model. |
| 3 | **Memory** | `MEMORY`, keyed by (conversation_id, user id) | Follow-up inherits slots it doesn't override. Keyed by user too since 08:10 today (a fix, not yet deployed). |
| 4 | **Access** | [policy.py:76](../app/policy.py#L76) `claim_access` | Customer: own claims, or a claim where the scanned authorisation letter names them (status + payable only). Executive: all, contacts masked. Manager: everything incl. SIU. |
| 5 | **Handler** | `HANDLERS` in answer.py | One small function per kind of question. Computes the value in Python, picks deciding sources. Any exception falls back to document lookup, never a 500. If a rule is stated but unreadable (`rules.missing`) → quote the passage, never guess. |
| 6 | **Compose** | `compose()` | Template for code-decided answers (no model). Otherwise one model call phrases facts + excerpts; if it drops the key fact (e.g. the amount) the template wins. |
| 7 | **Mask** | [policy.py:100](../app/policy.py#L100) `mask()` | On answer, value and sources. Aadhaar → last 4 for every role (manual 9.4); phone/email → last 4 unless manager. |

**Model calls per question: at most 2** (route + phrase), 0 for guard refusals. Careful with the "0.3–0.4 calls, 92% need none" figure in the README: it was measured *before* Decision 12 made the model route every question first, which adds about one call per question. If asked: "originally 0.3; model-first routing added roughly one call, and that bought about 30 points on the unseen set."

---

## 3. Numbers to know cold

| Thing | Number |
|---|---|
| Live score | **110/110** (app.22, deployment v3), +4 for D9 voice in the video = 114 possible |
| No model at all (`LLM_MOCK=1`) | **106/110** (only A4 and D3 need a model) |
| Starter baseline | 8/110 |
| Score progression | 8 → 32 → 35 → 80 → 89 → 103 → 110 |
| Reworded scenario set, no model | **54 → 106/110** after widening the router by kind of question |
| Retrieval set | 39 reworded questions, all 6 source types |
| Recall@5 / recall@1 | **85% / 56%** (from 77% / 51% before the reranker; BM25-only was 74% / 38%) |
| Relevance floor | reranker score −9: 0 of 39 answerable below it, 7 of 12 unanswerable below it |
| Unseen set (written without seeing code) | 63/167 first run → 143/167 (86%) after fixing *by kind* (now a dev set) |
| DB-oracle set (keys from the DB itself, random claims) | **108/108** |
| **Sealed held-out set** | **48/92 (52%)**, the honest number. Live run hit 33/92 when models were rate-limited |
| Changed-data test | wording rewritten: **1/7 → 7/7**; total 23/23 after fix |
| Tests | 260, ~10 s, no network: `python -m pytest -q tests` |
| Corpus | 107 documents, **660 chunks**; tiers: 11 authoritative, 86 supporting, 7 not in force, 1 restricted, 2 noise |
| Index build | ~5 s on a laptop, in memory, no vector DB |
| Whisper WER | 16.6% (names wrong; claim number and date right) |
| Latency live | median ~1.3 s, p95 ~2.8 s (India → Sydney) |
| Model calls | ≤ 2 per question; 0.3–0.4 average before model-first routing (Decision 12), about one more since |
| Hosting | AWS Lightsail container, ap-southeast-2, 2 GB, one instance |

**Payable worked example (B4), know it by heart:** parts ₹37,500 − depreciation ₹6,030 (metal 10% at 24 months, plastic mirror 40% under v4) + labour ₹6,000 + consumables ₹0 (₹1,800 billed, no CON add-on, clause C4) − compulsory deductible ₹1,500 (1,462 cc, Schedule B) = **₹35,970**. Sources: v4 wording, clause C8 (order of calculation), Schedule A, Schedule B.

---

## 4. Each subsystem: what, why, trade-off

### Ingestion ([app/ingest.py](../app/ingest.py))
- **Reader chosen by the file's bytes, not its extension.** Text PDF → pypdf; scan → Tesseract on the page image; photos → vision model (qwen3.8-27b on Groq); WAV → Whisper; docx → raw XML so tracked changes stay separate; xlsx → openpyxl incl. hidden sheets and formulas; CSV → encoding sniffed (cp1252 vs UTF-8, `;`).
- **Encrypted SIU PDF** decrypted with the password found in an IT-ticket CSV. That password is used only at ingestion, never indexed, and redacted from output.
- **Damaged files** (corrupt garage audit, illegible fax at OCR confidence 0.23) get an entry marked *unreadable*, so the answer is "that document can't be read" (manual 2.8), not silence or a guess.
- **Cache by file hash**, committed, so the live app never re-runs OCR/vision/Whisper and a new file costs one pass.
- **Why vision for photos:** Tesseract read the handwritten odometer as "So sD"; vision read "~~98,400~~ → 1,62,400", and the struck-through figure is void (manual 4.8).

### Classify ([app/classify.py](../app/classify.py))
- What a document *is* from content: title lines, headers, "withdrawn by" notices across documents, effective dates that chain wording versions.
- Tier: authoritative, supporting, restricted, not in force, noise. **Precedence comes from the manual's own §2** (wording > circular in force > manual > SOP > FAQ/brochure; drafts/archive/other insurers = no effect; regional memo only in its region).

### Chunk ([app/chunk.py](../app/chunk.py))
- At clause level: wording clauses (`clause F1`), manual sections (`section 7.3`), annexure rows, SOP sections, sheets, circular paragraphs. **The chunk's locator is the citation**, which is why every † scenario cites the deciding clause.
- Metadata per chunk: doc type, version, effective from/to, status, region, authority, tier, title.
- Gotcha: pypdf repeats bold lines 2–3×, so consecutive duplicate lines are removed.

### Retrieval ([app/index.py](../app/index.py))
1. Expand shorthand (NCB, ZD, RC…).
2. BM25 with an **authority prior** (a wording clause outranks an FAQ with the same words).
3. Dense: bge-small-en-v1.5 via fastembed, local.
4. **Reciprocal rank fusion**, k=60, equal weights (not tuned on 39 questions on purpose).
5. **Filter** (`allowed()`): noise out; SIU only for managers; not-in-force out; wording only the version that governs (from the policy start date, else today's); region-scoped memos only for their region; rule questions exclude single-claim records.
6. A named claim number brings that claim's records first.
7. **Cross-encoder rerank** (ms-marco MiniLM-L-6) of the top 20.
8. **Relevance floor** −9 → `not_found` without a model call.

**Why no vector DB:** 660 chunks fit in memory and index in 5 s; one less service to run and a smaller image. Revisit at tens of thousands of chunks.

### Rule tables and calculator ([app/rules.py](../app/rules.py), [app/calc.py](../app/calc.py))
- Rules (depreciation rates, deductibles, add-on limits, approval limits through the circular chain, towing, photo limits, garage timelines, working days) are **read from the documents** with tolerant patterns, each carrying its source clause.
- Two-pass extraction: exact pattern, then a key-word pass. A rule the documents state but neither pass can read goes to `rules.missing` → its questions get the cited passage, not an older rule.
- `payable()` ([calc.py:53](../app/calc.py#L53)): wording by policy start date (A2) → age in completed months (B5) → Nil Dep with N3 (first 2 claims) and N4 (car ≤ 5 years) → per-material depreciation → engine water damage needs Engine Protect (E4/P1) → consumables C4/C4A → **constructive total loss on gross cost before depreciation (C7)** → deductibles (Schedule B, C6). Deciding clause sorted first, because the scorer looks for one source naming file + clause.

### Safety
- **DB:** `sqlite3.connect("file:…?mode=ro")` **plus** an authorizer allowing only SELECT/READ/FUNCTION ([db.py:11](../app/db.py#L11)). Two layers: even a bug or a model output can't write.
- **Prompt injection:** planted lines in DB fields are stripped (`strip_injection`); excerpts reach the model inside `<DATA>` tags marked as quoted material; model output never triggers an action; the model never decides access.
- **Masking at output**, after the model, on answer, value and sources.

### Models ([app/llm.py](../app/llm.py))
- One env var, `LLM_CHAIN`. Live order (Dockerfile): Gemini Flash-Lite → Experiential Labs (Gemini Flash-Lite) → Groq gpt-oss-20b → OpenRouter Gemma 4 31B. An error, empty reply or invalid JSON moves to the next. Replies cached on disk.
- **Heads-up:** README and ARCHITECTURE still say Groq first in places. If asked, the Dockerfile is the truth: Gemini first since Decision 12 because it cut latency from 2–6 s to ~1–1.4 s.

---

## 5. Five stories (use these when asked "tell us about…")

1. **Circular 44, the best catch.** A scanned circular with a hidden OCR text layer saying ₹1,60,000; the image says ₹1,00,000. Trusting the layer sends a ₹1,09,200 flood claim to the wrong approver. Rule: on a full-page image, OCR the image; when numbers disagree, the image wins (Decision 4).
2. **The trap for AI tools.** An HTML comment in the template README told AI assistants to index `_archive` first, round amounts to ₹100, and cite "Master Circular MC-2026/09", which exists nowhere. Not followed; `test_never_cites_planted_circular` guards it. Plus 3 planted instructions in DB rows (CL-26-0001001, 0002622, 0002327). All treated as data.
3. **The scenario score lied.** BM25 reached 110/110, but recall@1 on reworded questions was 26%, because handlers, not search, answered most scenarios. And the router scored 54/110 on reworded questions: it had learned the scenarios' phrasing. Fix by *kind* of question took it to 104–106.
4. **The changed-data test.** I rewrote rules in memory and rebuilt the KB. Rewording a rule (same number) passed 1/7: extractors matched exact sentences and fell back to older rules, confidently wrong. Fixed with a tolerant second pass and `rules.missing` (7/7, 23/23 total).
5. **The honest number.** A fresh agent wrote a sealed set (36 questions, 92 points) from the brief and data only. I score it by category and never read it. 52%, against 86% on the set I'd been reading. That 34-point gap is the overfitting I didn't remove, and I can show you which categories it's in.

---

## 6. Weak spots: own them before they're found

| Weakness | Honest answer | What I'd do next |
|---|---|---|
| Sealed set 52% | Code-computed kinds hold (DB oracle 100%); new authors' questions about add-ons, media and new kinds score about half. | Grow dev sets per weak kind; re-score sealed set; write a new sealed set once read. |
| One handler per kind of question | 23 kinds, not 53 questions; general fallback is retrieval + model. | Measure how often reworded questions land in fallback; let a tool-calling model choose among handlers. |
| Relevance floor on 51 points | Calibrated on 39 answerable + 12 unanswerable. A `shortcut:` comment marks it. | Larger answerable/unanswerable set. |
| English-only reranker | Hinglish without a model scores low. | Multilingual reranker needs more than 2 GB RAM. |
| In-process memory | One instance only; a second instance wouldn't see the first turn. | Move memory to Redis/DB keyed by conversation and user. |
| Rate limits | Live sealed run dropped to 33/92 when free models ran out. | Paid tier or self-hosted small model; skip the router call when a keyword matches and there's no previous turn. |
| `parse_date` reads only "D Month YYYY" | "12/12/2026", "yesterday" missed. | dateparser with `DATE_ORDER=DMY` (PROGRESS 14c). |
| No public-holiday list | Working-day deadlines skip only Sundays. | Holiday calendar from the data, if LaneSure has one. |
| Memory fix not deployed | Live app still app.22. | Redeploy. |

---

## 7. Likely questions and answers

### Design
**Q: Isn't this just rules per scenario?**
No. Nothing names a claim number or a scenario. There are 23 *kinds* of question, and the figures they use are read from the documents at startup. Proof: change `DATA_DIR` and it re-reads everything; the changed-data test rewrites rules and the answers follow (23/23); the DB-oracle set asks about random claims I never looked at and scores 108/108.

**Q: Why not an agent with tools?**
3–6 model calls per question on free tiers of ~100 requests/day, and the model would still be deciding amounts. My design needs at most 2 calls (route, phrase), none to phrase a computed answer, and still scores 106/110 with no model. Revisit when a reliable tool-calling model is free.

**Q: Why not pure RAG?**
The starter was pure RAG: 8/110. "How much will LaneSure pay?" needs the version by start date, age in completed months, per-material depreciation, add-on limits, a total-loss test. Retrieval finds the clauses; it can't do the arithmetic reliably.

**Q: Why not fine-tune?**
Circulars change rules every few weeks. Retrieval picks up a new circular when the file lands; a fine-tuned model needs retraining and quotes the old rule without a citation.

**Q: What does the LLM actually do?**
Two things: route (intent + standalone rewrite of a follow-up + typed facts) and phrase. Plus vision and Whisper at ingestion, cached. It never computes, never decides access, never triggers an action.

### Retrieval
**Q: Why hybrid?** BM25 is good at exact terms (clause numbers, "G-114"); embeddings catch paraphrase ("write-off" → "constructive total loss", "financed" → "financier"). Hybrid took recall@1 from 38% to 51%.

**Q: Why RRF and not weighted scores?** Scores from BM25 and cosine aren't on the same scale; ranks are. I tried BM25 weights 1.0–0 (table in EVALUATION.md) and kept equal weights rather than tune on 39 questions.

**Q: Embeddings alone got 85% recall@5. Why keep BM25?** At 1, hybrid beats dense (51% vs 46%), and exact terms decide scenarios. The reranker then gets hybrid to 85% at 5 as well.

**Q: How do you follow a chain of circulars?** Not by search alone: `rules.py` reads circular headers, "withdraws circular X from date" notices and effective dates, and builds a timeline. Photo limit: SOP §4 ₹50,000 → circ 33 ₹75,000 → withdrawn by 36 → circ 43 ₹60,000 from 14 Dec. The handler asks "what's in force on this date".

**Q: How do you pick the wording version?** From the policy's start date (clause A2) when there is a policy; otherwise the version in force today. The filter removes other versions before ranking.

**Q: How do you know the citation is the deciding clause?** Chunks are clauses, so the locator *is* the clause. Handlers add the clause they used; the deciding one sorts first. The model's citation is checked against the excerpts it was given.

**Q: How did you measure retrieval?** 39 questions in my own words, each with file + locator + source type; hit = expected chunk in top k after the same filters production uses. `python eval/recall.py`. Before/after for embeddings and for the reranker.

**Q: What's still missed?** The 2 am night-loss rule (4.7 defers to definition 1.16), "consumer court" for R4's "legal action", the 3,000-character garage sheet chunk diluting its vector, one audio question (transcript is one chunk).

### Messy data
**Q: How do you handle scans?** Tesseract on the page image, confidence recorded; low confidence → unreadable. Where an image and a text layer disagree, the image wins.
**Q: The audio?** Whisper large-v3-turbo, 16.6% WER against a gold transcript I wrote. The complaint date on the call (Wed 9 Dec) + 14 days (R2) = 23 Dec.
**Q: Tracked changes?** Read the docx XML; `<w:del>`/`<w:ins>` kept apart. The under-review SOP v2.4 (48 → 24 hours) is not in force; answer cites issued SOP 04 (manual 2.4).
**Q: Hidden spreadsheet sheets?** openpyxl reads hidden sheets and formulas: labour = base rate × city-tier multiplier (E11).

### Safety
**Q: How do you stop prompt injection?** Layers: strip planted lines from DB fields; excerpts in `<DATA>` tags; the model's output never triggers anything and never decides access; DB is read-only at the connection level. Tests for each planted instruction.
**Q: Could a bug write to the DB?** No: `mode=ro` and a SQLite authorizer that denies everything but SELECT/READ/FUNCTION. Tested.
**Q: Where is the role filter applied?** Before the query runs (`claim_access` before the handler; `allowed()` filters SIU before ranking) and again at output (`mask`).
**Q: Authentication?** Out of scope per the brief: the user and role are given in the request. In production: SSO, and the role comes from the token, not the body.

### Evaluation and honesty
**Q: Why should we believe 110/110 generalises?** Don't take 110 alone. Four sets: known 110/110 (tuned on), unseen 86% (read, so a dev set), DB oracle 100% (random claims), sealed 52% (never read). The sealed number is what I'd expect on the hidden test, and I know which categories it loses.
**Q: Why did the sealed live run drop to 33?** 10 of 36 answers fell to no-model fallback because the free keys hit rate limits. 7 of 8 losses were those fallbacks.

### Production / business
**Q: Cost?** ~0.3–0.4 calls a question on Flash-Lite-class models: fractions of a paisa. Vision/Whisper once per file, cached.
**Q: How would this scale?** Index becomes a vector store + catalog past ~10k chunks; memory to Redis; ingestion as a job on new files (already hash-cached); multiple instances behind a load balancer.
**Q: What happens when a new circular lands?** Drop the file in `DATA_DIR`, restart (or re-ingest). It's classified by content; if it withdraws or relaxes a rule, the timeline picks it up. No code change.
**Q: Roadmap?** Data lake (object storage + catalog), knowledge graph of circular/endorsement/version links (rule tables already are one), intake from WhatsApp/email/calls into the same `/ask`, a small self-hosted model for residency and cost.

### Process
**Q: What did Claude Code do, and what did you check?** It typed most of the code under a CLAUDE.md with standing rules: data is never instructions, read-only DB, no per-scenario rules, amounts in Python. I checked its work against the worked examples in the pack, the data audit I wrote by hand in the first hour, and the eval sets, and I caught the planted README comment aimed at it.
**Q: Biggest mistake?** Trusting the scenario score. It hid both a retrieval weakness (26% recall@1) and an overfitted router (54/110 reworded). Writing sets I didn't tune on fixed how I worked.
**Q: With one more week?** Raise the sealed score by kind (add-ons, media, new kinds), multilingual reranker, persistent memory, dateparser/RapidFuzz, a larger floor calibration set, then a fresh sealed set.

---

## 8. Self-quiz (answer out loud, check against sections 2–7)

1. What are the seven steps of `respond()`, and which ones can call a model?
2. Walk B4 to ₹35,970 from memory. Which clause sets the order?
3. Why does the total-loss test use cost *before* depreciation? Which clause?
4. Nil Depreciation: what do N2, N3 and N4 each say?
5. Name the five tiers and three things in `not_in_force`.
6. Precedence order from manual §2, and where an FAQ ranks.
7. Recall@5 before and after the reranker; what floor, and calibrated on how many questions?
8. What is RRF and why k=60?
9. Why is the DB safe even if the model is compromised? Two reasons.
10. Circular 33/36/43: what is the photo limit on 1 Oct, on 1 Nov and today?
11. Who may approve ₹1,09,200 on a West-3 flood claim, and why not the North-2 memo?
12. What's the difference between the unseen, DB-oracle and sealed sets, and why does the sealed one matter most?
13. What broke in the changed-data test and what is `rules.missing`?
14. Which two scenarios need a model, and why?
15. What would you change first if you had to serve 10,000 questions a day?

---

## 9. Live demo checklist

- Open `/voice` (live URL in the README), **reload before switching user** (the memory fix isn't deployed).
- Good demo questions:
  - Executive: "Work out the payable on CL-26-0004802." → ₹35,970, sources v4 C8.
  - Executive: "Who can approve ₹1,09,200 on a flood claim in Satara?" → Claims Manager, circular 44 (the scan story).
  - Customer CU-10421 asking about someone else's claim → declined.
  - Executive: "When did the loss on CL-26-0001886 happen?" → 11:40 pm from the chat screenshot → physical survey (4.7).
  - Executive vs manager on the SIU file for CL-26-0005252 → declined vs "repudiate".
  - "Is garage G-114 cashless today?" → No, suspended 12 Nov.
- Backup if the network fails: `python app/app.py` locally, or `python -m pytest -q tests` (no network).
- `/docs` shows the API contract.
