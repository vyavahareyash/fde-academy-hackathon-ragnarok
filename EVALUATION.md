# Evaluation

All numbers below come from commands in this repository. The run log at the end has every scored run in order.

## Scorecard

Latest local run (19 Dec ~04:00, hybrid search, `qwen3:4b` answering lookups because the Groq and OpenRouter daily quotas were used up): **108 of 110**.

| Level | Points |
|---|---|
| 1 | 7 of 7 |
| 2 | 26 of 28 |
| 3 | 51 of 51 |
| 4 | 24 of 24 |

Still failing:
- **A4 (electric-car deductible should be "not found").** Schedule B is set by engine capacity, and an electric car has none. The small local model applied the 1,500 cc row anyway. It is a model judgement, not retrieval: the excerpt was there. The run before hybrid search passed it, with a different set of excerpts.

With no model at all (`LLM_MOCK=1`) the score is **106/110**. Only A4 and D3 need a model.

*The scorecard from the live URL replaces this section before submission (SCORECARD.md).*

## Retrieval

**Test set:** [eval/retrieval.jsonl](eval/retrieval.jsonl) has 39 questions written in my own words, not the scenario wording. Each names the file and the clause, section, sheet or paragraph that decides it, and its source type. They cover every source format: 20 text PDF, 5 scan, 3 image, 2 audio, 5 spreadsheet and 4 Word.

**Command:** `python eval/recall.py` (search only, no answer model).

A hit means a chunk with the expected file and locator is in the top k after the same role and rules filter that rule lookup uses.

| Source type | Questions | Recall@1 | Recall@5 |
|---|---|---|---|
| all | 39 | 51% | 77% |
| text PDF | 20 | 40% | 70% |
| scan | 5 | 80% | 80% |
| image | 3 | 67% | 100% |
| audio | 2 | 50% | 50% |
| spreadsheet | 5 | 40% | 80% |
| Word | 4 | 75% | 100% |

**The retrieval change measured: adding embeddings (bge-small, local) to BM25, fused by RRF k=60, plus a claim-number filter.**

| Search | Recall@1 | Recall@5 |
|---|---|---|
| Plain BM25 (no prior, no abbreviations, no filter) | 38% | 74% |
| BM25 with authority prior, abbreviations, rules-only filter | 26% → 36% with claim filter | 72% → 74% |
| **Hybrid: BM25 + embeddings, RRF (shipped)** | **51%** | **77%** |
| Embeddings only | 46% | 85% |
| Hybrid without authority prior | 51% | 77% |
| Hybrid without abbreviation expansion | 54% | 77% |
| Hybrid without rules-only filter | 51% | 74% |

**BM25 weight in the fusion (embeddings weigh 1):**

| BM25 weight | 1.0 | 0.7 | 0.5 | 0.3 | 0 |
|---|---|---|---|---|---|
| Recall@1 | 51% | 54% | 51% | 46% | 46% |
| Recall@5 | 77% | 77% | 77% | 82% | 85% |

**What this says:**
- The scenario score hid a retrieval weakness. BM25 had reached 110/110 on the scenarios, but only 26% recall@1 on reworded questions, because most scenarios are answered by deterministic handlers, not search.
- Embeddings fix paraphrase: "financed" finds "financier", and "write-off" finds "constructive total loss". The authority prior and the abbreviation table matter little once embeddings are in; the abbreviation table even costs 3 points of recall@1. I kept both because they decide scenario answers (FAQ against wording, "RC book"), and the scenarios measure that directly.
- Equal-weight RRF was kept rather than tuned on 39 questions.
- **Still missed at 5:**
  - The 2 am night-loss rule (manual 4.7, which says "night-time loss as defined in 1.16").
  - "Consumer court" for grievance R4 ("legal action").
  - The network garage sheet, whose single 3,000-character chunk dilutes its vector.
  - One of the two audio questions; the transcript is one chunk.

## Your own tests

**202 tests**, one command: `python -m pytest -q tests` (about 10 s; `LLM_MOCK=1` is set by the fixtures, so no model or network is used).

**The reworded scenario set:** [eval/questions.jsonl](eval/questions.jsonl) asks all 53 scenario questions again in other words, and [eval/key.jsonl](eval/key.jsonl) holds the official expectations for them.
- The rewordings are casual ("Any update on CL-26-0001184?", "where's my claim at"), Hinglish ("Nil dep hai toh tyre ka depreciation kitna lagega mere claim mein?"), and swap the scenario's verbs ("sign off" for "approve", "settlement" for "payable", "reported in time" for "intimated on time").
- I chose them because the hidden test rewords the questions.
- Run with `python tools/runner.py --url http://127.0.0.1:8000/ask --questions eval/questions.jsonl --out eval_answers.jsonl` and `python tools/score.py --key eval/key.jsonl --answers eval_answers.jsonl`. They also run inside the test suite (`test_reworded_scenario`).

| Set | No model (`LLM_MOCK=1`) |
|---|---|
| Scenario wording | 106 / 110 |
| Reworded, before widening the router | **54 / 110** |
| Reworded, after (and after the final review fixes) | **104 → 106 / 110** |

The first reworded run was the most useful measurement of the night. The keyword router had been matching the scenarios' phrasing, not the kind of question, and the scenario score could not show it. The fix widened each intent's vocabulary rather than adding cases:
- Who approves: "sign off", "which role".
- Payable: "settlement", "admissible", "what will I get", "compute".
- Status: "any update on", "what is happening with".
- Survey and intimation intents need a claim number; without one the question is about the rule.
- The SIU handler accepts "advise" and "reject" as well as "recommend".
- The other-insurer check needs two words found only in another insurer's document. One rare word ("submit") had made reworded F5 "not found".

| File | What it pins |
|---|---|
| `test_answer.py` | 49 scenario questions checked with the official `score.check`, plus reworded questions (a scenario in other words), model misroutes, garbage model replies, masking after the model, follow-ups after a refusal, a customer reading another claim's chat (declined), and a general SIU question (no "which claim?") |
| `test_calc.py` | every calculator amount to the rupee (wording by start date, completed months, per-material depreciation, Nil Depreciation N3/N4, Engine Protect, consumables C4/C4A, constructive total loss C7, deductibles) |
| `test_rules.py` | rules read from the documents: approval limits through the circular chain, photo limits, garages on a past date, the hidden labour multiplier, addenda by start date |
| `test_policy.py` | guard (legal advice, write actions), role access, the authorisation letter, Aadhaar and phone masking for every role, redaction of the SIU password, claim numbers split by OCR or speech |
| `test_ingest.py`, `test_chunks.py` | every format read by content not extension, the encrypted PDF, tracked changes, hidden sheets, the circular 44 image beating its text layer, clause-level chunk boundaries |
| `test_retrieval.py` | abbreviation expansion, wording above FAQ, a paraphrase with no shared word, a claim number bringing its records first |
| `test_db.py`, `test_contract.py`, `test_llm.py` | read-only database (writes refused by the SQLite authorizer), the `/ask` contract, `/voice`, the model fallback chain |

I chose them for the failure kinds the hidden test can produce: reworded questions, another `DATA_DIR`, models that are down or reply with garbage, and adversarial records.

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| Vision (qwen3.8-27b) for photos and Whisper for the WAV, both cached; the odometer read from the field note with its correction; rule lookup leaves out single-claim records | 103 | 110 | Yes |
| Claim-document handler (SIU role gate, chat time, unreadable fax, masked letter fields) and insurance abbreviation expansion | 89 | 97 | Yes |
| Router vocabulary widened by kind of question (measured on the reworded set, no model) | 54 | 104 | Yes; the original set stays at 106 |
| Hybrid search (embeddings + RRF + claim-number filter) | 110 | 108 | Yes: recall@1 rose from 26% to 51% on reworded questions; the 2 points lost are a small local model's judgement on A4 |

## Anything else you measured

- **Model calls and speed** (`python eval/metrics.py <server log>`): 0.30–0.40 model calls per question, and 92% of questions answered with no model call. Median latency is under 10 ms. p95 is 10–32 s, all of it waiting on the local fallback model while the free quotas were used up.
- **Transcription:** Whisper large-v3-turbo on the helpline WAV has 16.6% WER against `eval/gold` (`python eval/wer.py`). The errors are names ("LaneShare", "Menha"); the claim number and the date that decide E5 are right.
- **OCR against vision:** Tesseract read the handwritten odometer as "So sD" at 85% confidence. Vision read "98,400 (struck through) → 1,62,400". This is why every photo goes to vision (Decision 9).
- **Ingestion report:** 107 documents, 660 chunks. Tiers: 11 authoritative, 86 supporting, 7 not in force, 1 restricted, 2 noise.

| Format | Reader | Outcome | Documents |
|---|---|---|---|
| PDF (text) | pypdf | ok | 36 |
| PDF (text + figure) | pypdf + Tesseract on the figure | ok | 1 |
| PDF (scan) | Tesseract on the page image | ok | 4 |
| PDF (scan, fax) | Tesseract, confidence 0.23 | unreadable, answered "not found" | 1 |
| PDF (corrupt garage audit) | pypdf | unreadable | 1 |
| Markdown | text | ok | 54 |
| CSV | text, cp1252 or UTF-8 sniffed | ok | 2 |
| Word | docx XML, tracked changes kept apart | ok | 2 |
| Excel | openpyxl, hidden sheets and formulas | ok | 3 |
| Image | vision model | ok | 2 |
| Audio | Whisper | ok | 1 |

### Changed-data test (eval/changed_data.py)

Each variant edits one rule in memory (the files are never touched), rebuilds the knowledge base and asks the
questions that depend on it. Run without a model (LLM_MOCK=1), 19 Dec 02:20 IST:

| Kind of edit | Passed | What it shows |
|---|---|---|
| Control (no edit, reworded questions) | 6/7 | "within what time must … be reported" is routed as a time-of-loss question and asks for a claim number |
| Value (same sentence, new number) | 4/6 | Numbers are read from the documents, not hardcoded. Odometer: with the limit raised, the survey handler still says "refer" because the estimate is above the photo limit, which is a different rule |
| Wording (same number, rule rewritten) | 1/7 | **The rule extractors match exact sentences.** When one misses, the answer falls back to an older rule (photo limit ₹50,000 from the SOP), to no cap (pays ₹6,800 of ₹6,800), or to "no" (night-time survey): confident and wrong |
| Number (clause renumbered) | 2/2 | Clause labels are read from the documents |

**Fix (02:40):** each exact pattern is kept, and a second pass finds the clause by its key words and reads the figure
from it (towing split by "Metro" against "elsewhere", the photo limit from any sentence naming photographs, the estimate and a
rupee figure, and so on). A rule that a document states but no pass can read goes to `rules.missing`, and its
questions go to the cited-passage route instead of an older rule. The survey handler now treats "go to a Claims
Manager" as the referral rule. After the fix: control 7/7, value 6/6, wording 7/7, number 2/2, plus a held-out
"figure written in words" case that now quotes clause C4A instead of paying the whole bill. These rewordings were
also what the fix was tuned on, so 22/22 overstates the effect. Known sets unchanged: 106/110 and reworded 106/110 (no model).

### Unseen set (eval/unseen/, written without seeing the code)

68 questions in 64 scenarios. A fresh agent wrote them from the brief and the data only: 17 categories taken from the
45 scenarios, plus 11 predicted new ones. It checked its payout answers with its own calculator, which matches all
815 stored payouts. **First run, before any tuning on it: 63 of 167 points without a model** (L1 4/6, L2 12/46,
L3 27/75, L4 20/40). This is the honest held-out number. After the ownership refusals (a customer may name only their own claim or policy, whatever the question; "push it through" is an action request): 71/167, known sets unchanged. **With models on** (chain Groq → OpenRouter → Gemini Flash-Lite → qwen3:4b, 19 Dec ~03:15, in-process): unseen 101/167 (L1 5/6, L2 30/46, L3 42/75, L4 24/40), known set 110/110. The known set scored 106/110 under the same conditions.

## Run log

| Time | Commit | What changed | Points (of 110) | Median ms | Note |
|---|---|---|---|---|---|
| 18 Dec 23:2x | e046f08 | Starter baseline: page-level BM25 over text PDFs and Markdown, top 4 pages, one LLM call | 8 (L1 0/7, L2 2/28, L3 6/51, L4 0/24) | ~5,000 | F2, F3, F7 pass by luck of the answer text. 13 of 53 replies were "No model is configured" (empty content from gpt-oss-20b or the rate limit). Never sets `value`, never refuses, never queries the DB, cites "page N" so every † scenario fails |
| 19 Dec 01:0x | 494a9c0 (pre-fix) | Ingestion by format, clause chunks + metadata filter, read-only DB, guard/access/masking, router + DB intents; model used for routing and phrasing every answer | 32 (L1 7/7, L2 8/28, L3 9/51, L4 8/24) | 3,378 | 4.2 model calls/question: every model rate-limited and fell through (Groq ~10/min) |
| 19 Dec 01:1x | 494a9c0 | Keyword router first (model only for open or Hinglish questions); code-decided answers use a template, no model | 35 (L1 7/7, L2 8/28, L3 12/51, L4 8/24) | 977 (p95 7,715) | 1.13 model calls/question, 47% answered with zero model calls. Local chain ends in Ollama llama3.2 |
| 19 Dec 01:1x | 7b95161 | Calculator + rule tables + rule handlers (payable, approver, intimation relief, survey type, garages, labour, towing, photo limit, consumables, periods) | 80 (L1 7/7, L2 14/28, L3 39/51, L4 20/24) | ~0 (p95 2,996) | 0.26 model calls/question, 89% with zero calls. Failing: A3 A4 D2 F2 F4 F5 (document lookups, Task 10), E2 E5 E6 E7 E8 E9a (media, Task 11) |
| 19 Dec 01:2x | 82a190a | Deterministic depreciation-rate and add-on-cap handlers; document lookup answers in JSON with checked citations and labelled other-insurer/not-in-force excerpts | 89 (L1 7/7, L2 20/28, L3 42/51, L4 20/24) | ~0 (p95 10,040) | 0.57 model calls/question. Groq and OpenRouter rate-limited, so lookups fell to local llama3.2 (A4, D3, F4, F5 failed on it) |
| 19 Dec ~02:30 | e288ddd+ | Claim-document handler (SIU role gate, chat time, unreadable fax, masked letter fields); insurance abbreviation expansion (RC, NCB, ZD…); other-insurer-only term check gives not_found; FAQ challenges cite the top wording clause; qwen3:4b with thinking off | 103 (L1 7/7, L2 28/28, L3 48/51, L4 20/24) | p95 12,636 ms | 0.32 model calls/question, 92% with none. Groq and OpenRouter still rate-limited, so qwen3:4b answered. Left: E2a (handwriting), E5 (WAV) |
| 19 Dec ~03:15 | 24c508e+ | Vision (qwen3.8-27b on Groq) for photos, Whisper for the WAV (WER 16.6%), odometer from documents with correction, rule lookup leaves out claim records, spoken claim numbers joined | **110** (L1 7/7, L2 28/28, L3 51/51, L4 24/24) | p95 10,149 ms | 0.30 model calls/question, 92% with none. Groq chat and OpenRouter rate-limited, so qwen3:4b local answered lookups |
| 19 Dec ~04:00 | edafd7a | Hybrid search (bge-small embeddings + BM25, RRF k=60) and claim-number filter; retrieval eval set and recall script | 108 (L1 7/7, L2 26/28, L3 51/51, L4 24/24) | p95 32,095 ms | Recall@1 rose from 26% to 51% on 39 reworded questions. A4 lost on qwen3:4b with the new excerpts. No-model run (LLM_MOCK=1): 106 |
| 19 Dec ~04:50 | edafd7a+ | Reworded scenario set in eval/ (53 q); router vocabulary widened by kind of question; other-insurer check needs 2 words | no model: original 106, reworded 54 → 104 | — | Measured without a model (LLM_MOCK=1) |
| 19 Dec | f60ff15 | First live run, AWS Lightsail (ap-southeast-2), Groq → OpenRouter → Gemini chain | **108** live (L1 7/7, L2 26/28, L3 51/51, L4 24/24) | p95 2,754 ms | F5 lost: the answer names manual section 3.4, but the model cited Annexure A instead, so the source misses the deciding clause. Model judgement in `h_rule_lookup`, not a deploy fault |
| 19 Dec | (this commit) | Model routes first (intent, standalone follow-up, facts in the question); answers from stated facts for approval and survey; rejection-reason intent; fraud-flag count; lookup searches question + model phrase; highest-ranking passage with the answer is cited. Chain Gemini Flash-Lite first | known **110** (L1 7/7, L2 28/28, L3 51/51, L4 24/24); unseen 97 → **128–130**/167 | ~1–1.4 s/question uncached | Unseen varies 2 points between runs (U63 falls back to a quote when the lookup's model call fails). Still failing: version by date in generic lookups (U01, U50, U39), consumables with CON (U05, U32), acknowledge vs resolve (U41), CTL from stated facts (U64), ambiguous photo/physical key (U38) |
| 19 Dec | (this commit) | Document lookups search only the wording version in force on the policy's start date (from the policy record, or a date the question ties to the start); the lookup prompt states which version governs | known **110**/110; unseen 128–130 → **134**/167 | — | U01 and U50 (deductible by version) fixed. U39 is OCR, not version: Tesseract drops circular 33's "estimate ₹75,000" (conf 0.66), so no photo rule exists for 1 Oct |
| 19 Dec | (this commit) | Consumables handler: CON add-on from the policy record or the "CON" code; limit questions answer the governing cap (a quoted figure is checked, not paid); two named versions are compared. Lookups comparing versions read each named version. A computed rule handler beats the model's "rule_lookup" (photo_limit excluded: it has no fallback) | known **110**/110; unseen 134 → **142**/167 | — | U05, U32, U51 fixed. U51 first failed with both versions in the excerpts: Gemini Flash-Lite read v4 and v5 C4A as identical, so the computed handler now wins |

### Generalisation: four sets, one run (19 Dec, models on, Gemini Flash-Lite first)

The unseen set was used to choose fixes this session, so it is a development set now. Two new sets measure what that tuning did not see:
- **eval/db_oracle/**: 60 questions about random claims (`python eval/db_oracle.py`), with keys read from the database (statuses, 815 stored payouts, payments, rejection reasons, counts), never computed by our code. Policies with Nil Dep on a car over 5 years old are left out of the payout keys (the records break rule N4; we follow the rule).
- **eval/heldout2/**: sealed. A fresh agent wrote 36 questions (92 points) from the brief and the data only, without reading the code, our docs or our results. We score it by category only (`python eval/by_category.py`) and never open the questions, keys or answers. Once someone reads them, the set is spent and a new one is written.

| Set | Points | What it measures |
|---|---|---|
| Known (scenarios/) | 110/110 | tuned on |
| Unseen (eval/unseen/) | 143/167 (86%) | tuned on since 19 Dec |
| DB answers (eval/db_oracle/) | **108/108** | lookups and payouts on claims never looked at |
| **Sealed held-out (eval/heldout2/)** | **48/92 (52%)** | **the honest number** |

Sealed set by category: payout 12/19, refusals 4/7, survey type 3/7, add-on scope and caps 0/8, messy media 0/6, rule lookup by wording version 0/2, new kinds 3/16 (comparison across versions 0/3, combined amount 0/3, database aggregate 0/3, working-day deadline 0/4, why question 3/3); approval, garage status, grievance, intimation, not-in-data and source precedence all full.

**Reading:** the code-computed kinds hold on fresh claims (DB answers 100%), but the questions a new author writes about rules, add-ons, media and new kinds of question score about half. The 34-point gap between the unseen set and the sealed set is the overfitting this session's fixes did not remove.

| 19 Dec | (this commit) | Cross-encoder rerank (MiniLM-L-6, top 20, query with shorthand spelt out); relevance floor −9 sends a lookup to not_found; payout fallback words (Hinglish "paisa", "what will the customer get") | known 110; unseen 142 → 143; DB answers 103 → 108/108; sealed 48/92 | — | Recall@5 77% → 85%, recall@1 51% → 56% (eval/recall.py). Floor: eval/relevance_floor.py, 0 of 39 answerable below −9, 7 of 12 unanswerable below. Changed-data 23/23 |
| 19 Dec | (this commit) | Fix by kind: refusals (others' details, customer fraud questions, more action verbs), add-on clauses + policy add-on record, add-on parser off-by-one, working-day deadlines (ack R2, survey 4.9), DB aggregates and combined amounts, lakh amounts | no model: known 106/110, unseen 101/167, DB answers 108/108, dev refusals 22/25; with models (before the rate limits): dev refusals 25/25, known 110, unseen 143 | — | All hosted models rate-limited mid-session, so the sealed set was not re-scored. Changed-data 23/23, 257 tests |
| 19 Dec | (this commit) | Live sealed run on :ragnarok.app.20 | **sealed 33/92**, down from 48. 10 of 36 answers were in no-model fallback form (the live keys hit the same rate limits). 7 of the 8 lost questions were fallbacks. The 8th (approval) fails the same way on the old commit with no model, so it isn't a regression. 3 gained (add-ons, version lookup, working-day). | — | The no-model fallback showed a customer the manual's fraud-handling passages (a "why" question, failed on protected words). Fixed: customer lookups drop fraud/SIU/investigation passages (manual 10.3). 258 tests |
| 19 Dec | 7f3aa4d | Final live run on :ragnarok.app.22 (deployment v3): cite fix, reranker, refusal and add-on fixes, Gemini → Experiential Labs fallback | **110** live (L1 7/7, L2 28/28, L3 51/51, L4 24/24), up from 108 | — | F5 now cites manual section 3.4. SCORECARD.md regenerated from this run |
