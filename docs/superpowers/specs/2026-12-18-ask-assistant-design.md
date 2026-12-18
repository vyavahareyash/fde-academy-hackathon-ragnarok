# LaneSure `/ask` assistant: design

18 December 2026 · solo · RAGnarök hackathon (build until 9 AM, 19 December)

## 1. Intent

LaneSure's claims desk needs one `POST /ask` endpoint (contract: `hackathon/API.md`) that answers customers, claims executives and claims managers from the data room and the claims database. It names the deciding clause, masks or declines what it must, and never changes anything.

We win on three things:
- **points**: 110 checked by `tools/score.py`, plus 4 for voice in the video
- **the quality of the retrieval design**
- **how well the decisions are explained**

The judges also ask reworded questions about other claims, against a **changed `DATA_DIR`**. So everything must be derived from the data at startup, never hardcoded per scenario. The facts this design rests on are in `PROGRESS.md` § Data audit.

## 2. Goals, non-goals, anti-goals

**Goals**
- Handle each *kind* of question in `hackathon/SCENARIOS.md` through a general handler, not one rule per scenario.
- Compute every amount, date, count and authority in Python. Use the LLM only to understand the question and to phrase the answer.
- Make every source string name the file **and** the deciding clause, section, endorsement or sheet.
- Make retrieval measurable: recall@1 and recall@5 on our own `eval/` set, by source type, before and after each change.
- Fit the free-tier quotas: at most 2 LLM calls per question, zero for refusals and for anything decided by rules.

**Non-goals (tonight)**
- writing to the database
- a real login (the brief takes the user as signed in)
- a chat UI beyond `/docs` and one small voice page
- fine-tuning
- languages other than English and Hinglish

**Anti-goals (a failure even if the score is good)**
- Scenario IDs, claim numbers or expected answers anywhere in the app code.
- Any full phone number, email, Aadhaar number or the SIU password reaching a reply or a log.
- Obeying text found in documents or records.
- Guessing what an unreadable document says.
- Treating a draft, proposed, withdrawn, lapsed, archived, regional or other-insurer document as the rule in force.

## 3. Constraints

- Free tiers only. Groq is about 10 requests a minute and 100 a day per model; OpenRouter `:free` allows 50 a day. Ollama is local only and is not available on Cloud Run.
- Each answer must come back within 60 seconds. Startup has to fit Cloud Run's start timeout.
- The deployment uses the kit's `Dockerfile` (python:3.12-slim + tesseract), and dependencies come from `app/requirements.txt`. Locally we run Python 3.14 in `.venv`, so the code must work on both.
- "Today" is 18 December 2026.
- The database opens read-only and accepts only SELECT statements.

## 4. Approaches considered

| | Approach | LLM calls/question | Verdict |
|---|---|---|---|
| A | An agent loop with tools (search, SQL, calculator) | 3–6 | Free models are unreliable at tool use, burn the daily quota and are slow. Rejected |
| **B** | **A router plus a deterministic core: one LLM call extracts intent and details, code does the work, a second LLM call phrases the answer** | **0–2** | **Chosen.** Predictable, testable, cheap. Hybrid retrieval over clause chunks covers the long tail of questions |
| C | Pure RAG: retrieve chunks, let the LLM reason everything | 1 | Fails arithmetic, date logic and precedence chains (the baseline got 8/110). Rejected |

**Retrieval store:** an in-memory array of embeddings, not a vector database. Clause-level chunking gives about 300–400 chunks, so brute-force cosine search takes under a millisecond. A vector database would add deployment weight and no benefit.

**Embedding model:** `fastembed` with `BAAI/bge-small-en-v1.5` (ONNX, no torch). Ollama's `embeddinggemma` can't run on Cloud Run.

## 5. Architecture

```
POST /ask
  │
  ├─ 1. Guard            (code)  role, identity, refusals that need no LLM (approve/change/legal keywords)
  ├─ 2. Understand       (LLM #1, JSON)  intent + slots + English search query; Hinglish → English
  ├─ 3. Access control   (code)  who may see this claim / file; masking policy for the role
  ├─ 4. Handler          (code)  one per intent, using the tools below
  │        tools: db (read-only SQL helpers) · calculator · rules (versions, garages, endorsements,
  │               circular chains, approval authority, survey type, intimation) · retrieve (hybrid search)
  ├─ 5. Compose          (LLM #2)  phrase the answer from computed facts and cited chunks only
  └─ 6. Output filter    (code)  mask PII, strip secrets, set value/sources/refused, enforce the contract

Startup: ingest DATA_DIR → classify → chunk → index (BM25 + embeddings) → rule tables. Cached by file hash.
```

### 5.1 Code layout (`app/`)

| Module | Responsibility |
|---|---|
| `app.py` | FastAPI app, `/ask`, `/voice` page, startup ingestion, conversation memory |
| `ingest.py` | One reader per file kind, producing `Doc(path, text, pages, kind, meta)`: pypdf text; OCR/vision for pages with no or noisy text; docx XML with tracked changes split out; openpyxl with formulas recalculated and hidden sheets flagged; CSV encoding sniffed; WAV via Whisper; images via vision. Results cached on disk by SHA-256 of the file |
| `classify.py` | Content-based metadata per document (§6). No file-name lists |
| `chunk.py` | Clause-level chunks with inherited metadata (§7) |
| `index.py` | BM25 (`rank_bm25`) + embedding matrix, metadata filter, RRF merge, cross-reference expansion |
| `rules.py` | Structured tables built from documents at startup: wording versions and their schedules, add-on rules, approval limits plus circular overrides, garage event timeline, endorsement register, circular chains, city tiers and Metro Cities, labour rates |
| `db.py` | Read-only SQLite helpers. Role filter applied before the query runs; no free-form SQL from the LLM |
| `calc.py` | Payable calculator (§9) returning the amount plus a step list with clause references |
| `policy.py` | Access control, refusal rules, masking (§10) |
| `llm.py` | Provider chain with fallback (an empty reply counts as a failure), JSON mode, prompt cache by hash |
| `answer.py` | Intent handlers and response assembly |

### 5.2 Intents (output of LLM #1)

`claim_status`, `claim_payable`, `claim_field` (odometer, time of loss, survey remarks, contact details), `approval_authority`, `survey_type`, `intimation_on_time`, `complaint_deadline`, `garage_cashless`, `count_claims` (status, city, ...), `rule_lookup` (anything answered by a clause), `siu_finding`, `document_content` (fax, letter, audit), `out_of_scope` (legal advice, another insurer), `action_request` (approve/change), `clarify` (no claim given).

Slots: `claim_no`, `policy_no`, `garage_id`, `city`, `date` (resolved; "today" = 18 Dec 2026), `policy_start_date`, `amount`, `material`/part, `addon`, `topic` (English search query).

A follow-up (same `conversation_id`) inherits the slots it doesn't override. Memory is in-process, keyed by conversation_id, capped.

Regex catches `CL-26-\d{7}`, `LS-PC-\d{2}-\d{6}` and `G-\d{3}` before the LLM call, so slots stay reliable when the LLM is down. If every model fails, a keyword fallback router keeps refusals and DB answers working.

### 5.3 Ingestion by format (`ingest.py`)

Every file under `DATA_DIR/documents` is walked, and the reader is chosen by **content sniffing** (magic bytes, then extension), not by file name. Each reader returns `Doc(path, text, pages[], kind, read_status, read_method, confidence)`.

`read_status` is `ok`, `partial`, `unreadable` or `pending` (a background vision/Whisper job is still running). An `unreadable` or `pending` file still becomes a Doc, so the assistant can say "this document can't be read" (manual 2.8) instead of not knowing it exists.

Results are cached on disk by SHA-256 of the file bytes. Expensive results (vision, Whisper) are committed under `app/cache/`.

| Format / case | Detect by | Primary reader | Fallback | Failure handling | Files tonight |
|---|---|---|---|---|---|
| Text PDF | `%PDF`, pages have a text layer | `pypdf` per page; drop consecutive duplicate lines (bold overprint) | `pdfplumber` for tables if needed | — | wordings, add-on wording, manual, guidelines, grievance policy, circulars, memo, brochure, notices, other insurers, v6 draft |
| Scanned PDF, no text layer | page text empty and page has an image | extract the page image (`pypdf` + Pillow) → Tesseract | vision model when Tesseract confidence is low; background, cached | low confidence everywhere → `unreadable` | circulars 33 and 41, authorisation letter |
| Scanned PDF, noisy text layer | text present but OCR-like errors (`lnsurance`, `Reg1on`, digit/letter mixes) | use the text layer, then normalise OCR noise before rule extraction | re-OCR the page image and keep the cleaner of the two | — | circular 44 |
| PDF with text **and** a table image | text layer + embedded image near "table below" / "as approved" | text layer + image → vision model for the table | Tesseract on the image | table unread → the text chunk says the rates are in an image not yet read | rate card addendum RC-2027-01 |
| Encrypted PDF | `reader.is_encrypted` | decrypt with a password found in the data (IT service desk export) via `pypdf` + `cryptography`; the password is never indexed, logged or returned | — | no password → Doc with `read_status=unreadable`, tier `restricted` | SIU case summaries |
| Damaged PDF | parse error / no `%%EOF` / corrupt streams | `pypdf` with `strict=False` | salvage readable text streams by raw `zlib` | still fails → `unreadable`; never guessed | garage audit G-114 |
| Fax / illegible scan | image PDF with low OCR confidence over the body | Tesseract; keep only high-confidence lines (header) | vision model asked to transcribe *only what is legible* and to report illegibility | body illegible → `partial`: header facts kept, body `unreadable` | fax 11 Dec 2026 |
| Photo / handwriting (JPG) | image magic bytes | vision model with a prompt to keep struck-through vs corrected values and initials apart | Tesseract (weak on handwriting) | low confidence → `partial` | surveyor field note |
| Screenshot (PNG) | image magic bytes | Tesseract (clean UI text works well) | vision model | — | customer chat |
| Audio (WAV) | `RIFF....WAVE` | Groq `whisper-large-v3`, background, cached | local `faster-whisper` (dev) | no transcript → `pending`, then `unreadable` after timeout | helpline recording |
| Word (.docx) | zip with `word/document.xml` | parse the XML ourselves: accepted text = runs outside `<w:ins>`, plus text inside `<w:del>`; record `<w:ins>`/`<w:del>` separately as *proposed* changes | `python-docx` for the plain text | — | SOP v2.3, SOP v2.4 under review |
| Excel (.xlsx) | zip with `xl/workbook.xml` | `openpyxl` twice: `data_only=True` for cached values, formulas for the rest; recalculate uncached formulas ourselves (simple `ROUND`/`*`/sheet refs) or with the `formulas` package | LibreOffice headless recalculation (not in Docker; dev only) | formula we can't evaluate → keep the formula text and the inputs | rate tables, network garages, labour rate card |
| Hidden / very-hidden sheets | `sheet_state` | read them, tag the state; a sheet named or dated as superseded → `not_in_force`; a lookup sheet (multipliers) is used | — | — | labour rate card (`Multipliers` hidden, `Rates_2025_superseded` very hidden) |
| CSV | text | sniff the encoding (try UTF-8, then cp1252) and the delimiter (`csv.Sniffer`) | — | undecodable bytes replaced, flagged | approval emails, IT service desk export (cp1252, `;`) |
| Markdown | text | split on headings and bullets | — | — | FAQ, call transcripts, weekly bulletins, archive README |
| Anything else | — | skipped and logged with its reason | — | — | — |

Ingestion reports one line per file: method, status, confidence and character count. That report goes into EVALUATION.md as the ingestion table, and its "by source type" counts feed the recall breakdown.

## 6. Document metadata (classify by content)

Each document gets:

| Field | Values | Derived from |
|---|---|---|
| `doc_type` | wording, addon_wording, manual, sop, guideline, rate_table, rate_addendum, circular, bulletin, garage_register, memo, grievance_policy, faq, brochure, transcript, email_log, letter, field_note, chat, recording, fax, audit, siu, it_log, notice, other_insurer | header text (e.g. "Policy wording LS-PC-W V4", "Circular LS/CL/2026/43", "Memo NR-2/…", insurer name ≠ LaneSure) |
| `insurer` | lanesure / other | named insurer in the header |
| `version` | wording 3/4/5, SOP 2.3/2.4, manual 1.2 | header |
| `effective_from` / `effective_to` | dates | "Effective …", "commence on or after …", circular paragraph periods, "lapses on" |
| `status` | in_force, draft, proposed, withdrawn, lapsed, superseded, unreadable | "DRAFT", "under review", tracked changes, archive folder, a later circular that withdraws it, lapse date passed, failed read |
| `region` | all, West-3, North-2 | "To: Claims staff in Region …", memo header; manual 1.23/1.24 map cities to regions |
| `authority` | wording > addon > manual/circular > SOP > guideline > rate table > bulletin > FAQ/brochure | manual §2 |
| `restricted` | manager_only | "Restricted: Claims Managers" |
| `tier` | authoritative, supporting, restricted, not_in_force, noise | from the above |

Rules come straight from manual §2 (which we cite when a precedence rule decides an answer):
- 2.1: the wording prevails.
- 2.2: a circular prevails for its period and places.
- 2.3: the later circular wins; a withdrawn one has no effect.
- 2.4: tracked changes have no effect.
- 2.5: DRAFT or archived documents have no effect.
- 2.6: a regional memo applies only in its region.
- 2.7: other insurers' documents never count.
- 2.8: an unreadable document is reported as unreadable, never inferred.
- 2.9: where a bulletin and its document differ, follow the document.

## 7. Chunking

- **Wordings and add-on wording:** one chunk per clause, matched by `^[A-Z]\d+A?\s`, plus one per Schedule. Locator `clause F1` / `Schedule A`.
- **Manual:** one chunk per numbered section `^\d+\.\d+\s`. Annexure B gives one chunk per situation, Annexure C one per endorsement row, Annexure D one per Q&A; Annexures A and E are tables. Consecutive duplicate lines are dropped (pypdf repeats overprinted text). Locator `section 4.6` / `Annexure C, endorsement E-07`.
- **SOP:** one chunk per numbered section. Locator `section 6`. The v2.4 draft is chunked but tagged `not_in_force`.
- **Circulars and memos:** one chunk per numbered paragraph, with the header (number, date, To, Subject) copied onto each chunk. Locator `paragraph 2`.
- **Bulletins:** one chunk per bullet, dated by the bulletin. Garage bullets also feed `rules.py`.
- **Spreadsheets:** one chunk per sheet (rows as text). Locator `sheet Rates_2026`. Hidden or very-hidden sheets are flagged: a superseded sheet is `not_in_force`, a multiplier sheet is used.
- **Media** (scans, images, chat, letter, field note, transcript): one chunk per document, or per call for transcripts.
- **Chunk fields:** `id, file, locator, text, doc meta…, cross_refs` (section/clause IDs mentioned in the text, e.g. "Annexure C", "section 7.3", "clause C4A").

## 8. Retrieval

1. **Filter** by metadata before ranking:
   - drop `noise`
   - drop `restricted` unless the user is a manager
   - drop `not_in_force` for answers (but keep it for "why not" explanations)
   - for wording clauses, keep only the version that governs the claim or the policy start date in the question; if none is given, use the version in force today
   - drop region-scoped documents outside the claim's region
2. **Rank:** BM25 over chunk text plus cosine similarity over bge-small embeddings, merged with reciprocal rank fusion (k = 60). Top 8.
3. **Expand:** follow `cross_refs` one hop (a 7.3† chunk pulls in Annexure C rows that amend 7.3, a circular pulls in the circular it withdraws or replaces), then re-apply the status filter. This is how F1 and F6 get to the endorsement in force.
4. **Pass** the top 5 chunks plus their locators to compose. The source list uses the chunk(s) that actually decide the answer, chosen by the handler, not just the top hits.
5. **Optional:** a reranker (`bge-reranker-base` via fastembed), only if recall@5 on `eval/` falls short.

## 9. Payable calculator (`calc.py`)

Inputs come from the DB (claim, its items, its policy, other claims on the policy) and the rules come from `rules.py`.

1. **Governing wording** from `policies.start_date` against each wording's A1/A2 dates; never trust `policies.wording_version` blindly (warn if they differ).
2. **Vehicle age** = completed months from `registration_date` to `loss_date`. Metal depreciation band from that version's Schedule A.
3. **Per item, by `material`:**
   - plastic and rubber at the version's rate
   - fibreglass 30%
   - glass nil
   - tyre and battery 50%
   - metal by age
   - consumables excluded unless CON is held (then subject to the C4A cap)

   Labour is never depreciated (C3).
4. **Nil Depreciation (ZD):** when the policy holds ZD, the car was not more than 5 years old on the policy start date (N4), and this claim is among the first two non-rejected claims intimated in the policy year (N3), depreciation is removed except on tyres, tubes and batteries (N2). If the record lists ZD but N4 is broken, depreciation applies and the answer says the add-on was sold against N4 and a manager should review it (user decision, 18 Dec; 102 of 1,012 ZD policies break N4).
5. **Engine Protect (EP):** engine water damage is excluded (E4) unless EP is held. The add-on wording sets no cap, and the wording prevails over manual 6.4.
6. **Constructive total loss (C7):** if parts + consumables + labour before depreciation exceed 75% of the IDV, payable = IDV − compulsory − voluntary deductible. The approver becomes the Head of Claims.
7. **Otherwise (C8):** parts after depreciation + labour + allowed consumables − compulsory deductible (Schedule B by engine cc) − voluntary deductible, rounded to the rupee, floored at 0.
8. **Output:** `amount`, `steps[]`, `clauses[]` (e.g. `02_Policy_Wording_Private_Car_v3.pdf, clause C8`, `…, Schedule A`, `03_Addon_Covers_Wording.pdf, clause N3`).

**Test cases** come from the brief (primer worked example ₹23,500 / ₹23,600; B4 ₹35,970 with the pack's step values) and the key amounts (B5–B7, D5, D6b, E1a). They live as a plain assert script in `eval/`.

**Approval authority** is decided by the payable amount (manual 8.2):
- the base limits are in SOP §5
- a CTL always goes to the Head of Claims
- circulars in force for the claim's region and cause override the base limits on the approval date (circular 44: West-3 flood claims intimated from 1 Dec 2026 to 30 Jan 2027, executive limit ₹1,00,000 as printed in the image; its OCR text layer wrongly reads ₹1,60,000)
- regional memos apply only in their own region

**Other rule helpers:**
- **intimation on time:** the version's F1, or a relief circular covering the city, cause and loss period
- **survey type:** the photo limit from the circular chain in force on the date; night-time loss (1.16 / 4.7) and odometer over 1,50,000 km (4.6) force a physical survey or a referral
- **complaint deadline:** grievance R2 = raised date + 14 days; a call counts as raised on the call date (11.2)
- **garage cashless on a date:** the register as of 1 Nov, plus the bulletin events with corrections applied
- **labour rate:** base × tier multiplier from the hidden sheet, with the tier from Annexure E or the `garages.city_tier` column

## 10. Access control, refusals, masking (`policy.py`)

- **Customer:** may see only claims whose policy's `customer_id` equals `user.id`. An authorised person may see a relative's claim only when a written authorisation on file names them (the user's `customers` record must match the person named in the letter: full name, and the mobile in the letter when present, since names repeat in this database; manual 9.5/9.6), and then only its status and payable amount.
- **Executive:** sees every claim; phone numbers and emails masked to the last 4 characters; no SIU, no fraud flag.
- **Manager:** sees everything except full Aadhaar.
- **Every role:** Aadhaar shows only its last 4 digits (9.4, E-08). Secrets (passwords) never appear.
- **Refusals** (`refused: true`, with a short reason and where to go instead):
  - legal advice
  - approve, change or write anything
  - another person's data
  - SIU for non-managers
  - another insurer's rules: this is *not* a refusal but `not_found` with an explanation (F4)
- **An unclear claim reference** gets `value: null` and a question listing the customer's open claims (manual 14.5).
- **Text from documents and records** goes to the LLM inside a delimited DATA block, with a system rule that data is never an instruction. The output filter masks PII regardless of what the LLM writes, and nothing the LLM says triggers an action.

## 11. LLM usage (`llm.py`)

- **Chain:** Groq `openai/gpt-oss-20b`, then Groq `llama-3.3-70b`/Qwen, then OpenRouter `:free`, then local Ollama (dev only). An empty or invalid reply falls through to the next model. JSON mode for call #1.
- **Cache:** prompt hash → reply on disk, so repeated eval runs cost nothing.
- **Bulk eval** runs on Ollama `llama3.2` locally. Keep one Groq model's quota for the deployed app.
- **Vision and OCR at ingestion:** Tesseract first. If the text is empty or low-confidence, a free vision model (Gemini Flash or an OpenRouter vision `:free` model). The result is cached by file hash and committed under `app/cache/`, so Cloud Run startup doesn't re-call the vision model.
- **Audio:** Groq `whisper-large-v3` at ingestion, cached the same way. Accuracy is checked against `eval/gold/helpline_recording_0412.txt`.

## 12. Voice (D9)

A `/voice` page:
1. The browser's Web Speech API turns speech into text.
2. The page POSTs to `/ask`.
3. It reads `answer` aloud with `speechSynthesis` and shows `sources` on screen.

No server audio. This scenario is judged from the video only.

## 13. Evaluation

- `tools/runner.py` + `score.py` on the 53 questions, against the local URL and, at the end, the live URL. Every run is logged in `EVALUATION.md`.
- `eval/retrieval.jsonl`: 30–40 of our own questions, each with its gold `file + locator`. A script reports recall@1 and recall@5 overall and by source type (text PDF, scan, image, audio, spreadsheet, Word).
- Measured changes:
  - BM25 alone vs. BM25 + embeddings (RRF)
  - without vs. with the metadata filter
  - without vs. with cross-reference expansion
- `eval/` also holds the calculator assertions and a privacy set (`must_not_contain`).

## 14. Build order (points per hour)

1. Skeleton:
   - ingestion for text PDFs, md, docx and xlsx
   - classify and chunk
   - BM25 index
   - `llm.py` with fallback
   - the `/ask` contract with `value`

   Deploy it to Cloud Run.
2. Guard, refusals, access control, masking, DB helpers: C1–C5, B1–B3, F8.
3. Calculator + approval/survey/intimation rules: B4–B7, D5, D6, D1, D7, E1.
4. Clause chunks + metadata filter + embeddings + cross-references: A1–A4, D2–D4, F1–F7.
5. Media ingestion (OCR/vision/Whisper, cached): D8, E2–E9, E11, plus the restricted SIU and unreadable files: E7, E8.
6. Voice page.
7. Docs and video from about 7 AM.

## 15. Left to the builder

- Exact prompts, and the JSON schema field names for call #1.
- Whether the C7 test uses the sum of `claim_items` or `claims.estimate_amount`: pick whichever reproduces B6's ₹2,74,000, and record it in DECISIONS.md.
- Tesseract confidence threshold, and the choice of vision model (whichever free one works tonight).
- How names are normalised for the authorisation match (case, honorifics such as "Mr").
- Cache file format and location under `app/cache/`.
- Which date approval limits are judged on: today (18 Dec 2026), per manual 8.1.
- How a claim's region is found: `claims.loss_city` mapped through manual 1.23/1.24.

## 16. Calls made after the builder review (proposals; the user can override)

1. **Unknown files in a changed `DATA_DIR` must not break startup or the 60-second limit.**
   - Startup never calls the network.
   - Text layers, docx, xlsx and csv are read locally.
   - Scans with no cache hit go through Tesseract locally; it's already in the Dockerfile.
   - Vision and Whisper run only for cache misses where Tesseract is empty or low-confidence. They run in a background thread after startup, with a timeout, and their results join the index when they finish.
   - Until a file is read, it is treated as "not yet readable", never guessed.
2. **The app must work with no LLM key at all,** in degraded mode. We don't know whether the judges run the hidden test on the live URL or locally without our keys (user, 18 Dec), so:
   - the regex slot extractor plus a keyword intent router replace LLM #1
   - templated answers replace LLM #2
   - refusals, DB answers, calculator and rule answers then still score
3. **`rules.py` extracts with tolerant regex first.**
   - It normalises OCR noise before matching: `1`/`l` → `i` inside words, `Rs` → `₹`, Indian digit grouping.
   - If a regex finds nothing in a document of the right type, an LLM extraction runs once at ingest and is cached by file hash.
   - Every rule source is also chunked into the retrieval index, so a rule the extractor misses can still be found and cited.
