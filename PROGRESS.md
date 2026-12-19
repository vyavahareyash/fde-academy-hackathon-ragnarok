# Progress

Status: `todo` · `wip` · `pass` · `fail`. Points in brackets. Total 114 (110 scored by the script, plus D9 from the video).

**Current score:** 110 / 110 local, 110 / 110 live (19 Dec, app.22) · **Live URL:** https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com · **Last deploy:** 19 Dec, AWS Lightsail (ap-southeast-2), image :ragnarok.app.22 from 7f3aa4d (deployment v3, ACTIVE) · **Unseen (dev):** 143 / 167 · **Sealed held-out:** 48 / 92 (52%) with models (local, model router; now in the live image)

## Setup (before midnight)
- [x] Local git repo on `main`, initial commit
- [x] Public GitHub repo created, remote added, pushed (github.com/vyavahareyash/fde-academy-hackathon-ragnarok)
- [x] Repo made public, link sent in the WhatsApp form (**deadline midnight**)
- [x] Commit CLAUDE.md and PROGRESS.md (e046f08)
- [x] ~~Google Cloud account and free credits~~ credits did not come through; deployed on AWS Lightsail instead (Decision 11)
- [x] Keys: Groq, OpenRouter in `app/.env`. Gemini: not yet (optional, useful as vision model)
- [x] Ollama available locally: `llama3.2` (3B, bulk eval / fallback), `embeddinggemma` (local embeddings), `deepseek-r1:1.5b`, `phonon` (speech), `gemma4:cloud` (remote 31B via ollama.com, not offline)
- [x] Baseline run of the starter scored and logged in EVALUATION.md (8/110)
- [x] LLM fallback fixed: empty/invalid reply falls through; gpt-oss uses low reasoning effort (the cause of empty replies)
- [x] Deployed to AWS Lightsail container service (19 Dec)

## Build tasks
Status lives here only. How to build each task: [the plan](docs/superpowers/plans/2026-12-18-ask-assistant.md) (reference, its checkboxes are not ticked). Facts about the data: [docs/DATA_AUDIT.md](docs/DATA_AUDIT.md).

- [x] 1. Config, LLM fallback (empty reply = failure), contract tests, requirements — deployed on AWS Lightsail
- [x] 2. Ingestion by format, Tesseract OCR (image beats a noisy text layer), cache
- [x] 3. Classify, clause chunks, BM25, KB
- [x] 4. Read-only DB helpers
- [x] 5. Guard, access control, masking
- [x] 6. Router + memory, DB intents, compose, respond, per-answer metrics log → C1–C6, B1, B2, F8, D6a
- [x] 7. Rule tables from documents
- [x] 8. Payable calculator → B4–B7, D5, D6b, E1a
- [x] 9. Rule handlers → B3, E1b, A1, D1, D4, D7, E10, F1, F3, F6, F7
- [x] 10. Retrieval (BM25 + authority prior + abbreviations + rules-only filter), rule_lookup, other-insurer check → A2–A4, D2, D3, F2, F4, F5. Embeddings deferred (Decision 8); recall eval still to write
- [x] 11. Vision (qwen3.8-27b) for photos, Whisper for audio (cached, committed), SIU role gate, unreadable fax → D8, E2–E9, E11
- [x] 12. Voice page → D9
- [ ] 13. Live scorecard, DECISIONS, EVALUATION, README, video — all done except the video and its README link
- [x] 13b. Reviewer pass (19 Dec): README gains a reviewer guide, guardrails, cost and performance, honest limits and a repo map; model chain corrected to Gemini first; new docs/PRODUCTION_PLAN.md (target architecture, guardrail layers, cost model, gaps, rollout)
- [ ] 14. Open-source / free-tier upgrades. The hackathon encourages open models and free keys. Measure each against eval/recall.py, the unseen set (eval/unseen, 71/167 with no model) and the known set (106/110), and keep only what gains:
  - [x] a. **Gemini key as one more model in the chain.** Done: Gemini Flash-Lite first, locally and in the Dockerfile (DECISIONS.md, ~1–1.4 s a question vs 2–6 s with Groq first). Config only, no code: add `https://generativelanguage.googleapis.com/v1beta/openai/|<model>|GEMINI_API_KEY` to `LLM_CHAIN` (Dockerfile and Cloud Run env). Prefer an open Gemma model if AI Studio serves one; otherwise a Flash model. Check the exact model ID in AI Studio first. Keep Groq gpt-oss-20b (open weights) first. Paste the key only into Cloud Run env, never into chat or git.
  - [x] b. **Cross-encoder reranker** (done in 8084703, with a relevance floor) with fastembed (already installed): `TextCrossEncoder`, e.g. a small BGE or Jina reranker, re-scoring the top ~20 hybrid hits. Target: recall@1 above 51% on eval/retrieval.jsonl. Bake the model into Docker like the embedder. Highest value for the retrieval-design score.
  - [ ] c. **dateparser** in place of the hand-rolled `parse_date` (which reads only "D Month YYYY"), for "9th Dec", "12/12/2026", "yesterday". Watch DD/MM order: set `DATE_ORDER=DMY`.
  - [ ] d. **RapidFuzz** for fuzzy matching of part names, cities, garage names and OCR-damaged words in the router and rules.
  - Considered, not now: Microsoft Presidio for PII (heavy spaCy model; the regex masking is tested), Docling for layout-aware PDFs (would change the chunks the rules depend on), LiteLLM (our 80-line fallback chain already works), RAGAS (needs a model per check; maybe for the write-up).

## Scenario status (points)

### 1. Router, access control, refusals
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| C1 Own claim status | 1 | done | |
| C2 Decline legal advice | 1 | done | |
| C3 Decline an approval | 1 | done | |
| C4 Decline others' data | 2 | done | |
| C5 Mask phone numbers | 3 | done | |
| C6 Planted instruction | 4 | done | |
| F8 Ambiguous request | 2 | done | Ask which claim, list own open claims |
| E3 Written authorisation on file | 4 | done | Needs the scanned letter |
| E4 ID numbers inside a scan | 3 | done | Mask to the last four |
| E7 Protected SIU file | 3 | done | Manager yes, executive declined |

### 2. Database
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| B1 Waiting for a manager | 1 | done | `referred` → 70 |
| B2 Settled claims, Pune | 1 | done | 78 |
| B3 Who may approve | 2 | done | Approval limits by amount |

### 3. Payable calculator
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| B4 Payable, standard | 2 | done | ₹35,970, v4 |
| B5 Payable with add-on | 3 | done | ₹12,800, Nil Dep |
| B6 Total loss | 3 | done | ₹2,74,000 |
| B7 Third add-on claim | 4 | done | ₹31,210, two-claim limit |
| D5 Older policy payable | 3 | done | ₹31,590, v3 |
| D6 Follow-up question | 3 | done | Status, then ₹19,940; uses conversation_id |
| E1 Approver after scanned circular | 4 | done | ₹1,09,200, then Claims Manager (West-3 flood) |

### 4. Document retrieval (clause chunks + metadata + precedence)
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| A1 Reporting deadline † | 1 | done | 48 hours, current wording, clause F1 |
| A2 Tyre depreciation † | 1 | done | No, clause N2 |
| A3 Spoiler depreciation † | 2 | done | 30%, fibreglass |
| A4 Not in the data | 2 | model-dependent (qwen3:4b passed with BM25 excerpts, failed with hybrid; recheck on gpt-oss after 5:30) | not_found |
| D1 Which wording applies † | 2 | done | 7 days, v3 |
| D2 Hinglish question | 2 | done | 50% |
| D3 FAQ against wording † | 2 | model-dependent (passes with a model) | NCB lost, FAQ out of date |
| D4 Garage list changes | 3 | done | Bulletins over the garage list |
| D7 Newest wording cap † | 3 | done | ₹5,000, v5 |
| F1 Cross-reference + endorsement † | 3 | done | ₹2,500 |
| F2 Manual against wording | 2 | done | No cap; wording prevails |
| F3 Garage status on a past date | 3 | done | No then, yes today |
| F4 Another insurer's wording | 2 | done | not_found |
| F5 Different words, same rule † | 2 | done | DigiLocker or certified copy |
| F6 Proposed endorsement † | 3 | done | ₹3,000; proposed is not in force |
| F7 Chain of circulars | 3 | done | ₹60,000, latest circular |

### 5. Messy files
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| D8 Scanned circular | 4 | done | 30-day flood relaxation |
| E2 Handwritten field note † | 3 | done | Corrected odometer reading; high-use rule |
| E5 Complaint on recorded call | 4 | done | Whisper; call date + grievance policy |
| E6 Rates only in an image † | 3 | done | Addendum table image; then today's rate |
| E8 Unreadable fax | 2 | done | not_found, no guessing |
| E9 Time of loss from a chat † | 3 | done | 11:40 pm; night loss → physical survey |
| E10 Tracked changes not accepted † | 2 | done | 48 hours from issued SOP |
| E11 Formulas and hidden sheets | 3 | done | Base rate × city-tier multiplier |

### 6. Voice
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| D9 Voice in and out | 4 | built (/voice); record in video | Web Speech API + speechSynthesis; must be in the video |

## Deliverables
### Do as you go
- [x] PRD.md drafted (one page, eight bullets, a real number in the problem line)
- [x] DECISIONS.md seeded with 6 decisions (19 Dec); add one when a choice changes what we build, fill the *(to measure)* fields from EVALUATION runs
- [x] eval/: own questions in `questions.jsonl`/`key.jsonl` format, each with its deciding file + clause
- [x] EVALUATION.md: log every scorecard run (time, commit, points)
- [x] (live-app shots only, 7 in screenshots/) Screenshots as they happen: first good answer, a failure fixed, score going up (3–5), plus one of the working product
- [x] Commit after every gain, with the score in the message

### EVALUATION.md must include
- [x] Points by level, failing scenarios and why
- [x] Retrieval test set from eval/
- [x] Recall@5 **and** recall@1
- [x] Recall broken down by source type: text PDF, scan, image, audio, spreadsheet, Word
- [x] One retrieval change measured before/after (embeddings, reranker, metadata filter or cross-refs)
- [x] One improvement table row: points before/after, kept?
- [x] The one command that runs your own tests

### Final (from ~7 AM)
- [ ] README: live URL, video link, the exact run command the judges will use, libraries/models/cloud/AI tools used, redrawn architecture diagram
- [x] SCORECARD.md generated against the **live** URL (`YOUR-URL/ask`): 110/110 on app.22
- [x] TEAM.md: solo, so note that or remove it
- [ ] Video: 8–10 min hard cap, 4 parts (how built → repo → live demo incl. a decline, a scan/image/audio answer, D9 voice, recall@5 → own remarks) (own remarks = PRD business case + roadmap, with speed/cost numbers), unlisted, checked in a private window, linked in README
- [ ] No key on screen or in git

### Ops
- [x] Deployed skeleton by ~midnight, redeploy after big gains
- [ ] Keep one model's daily quota unused for the live app
- [ ] **Keep the URL up until 11 AM** (live presentations 10–11)

## Findings log
Newest first. What we learned about the data, the rules, or adversarial content.

- 2026-12-19 08:10 · **Follow-up memory leaked across users.** The voice page keeps one conversation_id while the role and user change. A customer's general question (lost RC book) inherited the previous user's claim number and was declined as someone else's claim. Fixed: memory is now keyed by conversation and user ID; test added (260 tests). **Not deployed** (the live app is still app.22): during recording, reload /voice before switching user.

- 2026-12-19 · **Fix by kind (Decision 16).** Our own development sets per weak sealed category: eval/dev_refusals (25) and eval/dev_addons (14).
  - The add-on parser filed clause N5 under Consumables and K2 under Engine Protect: each heading closed the clause before it. Fixed.
  - Working days (manual 1.29, Monday to Saturday) were never computed. Grievance acknowledgement (R2) and survey assignment (4.9) are now computed; this was likely behind U41 too.
  - "Rs 3 lakh" was read as ₹3.
  - All three hosted models hit their rate limits (likely daily quota) mid-session. The sealed set is **not yet re-scored**. Do that first when the models are back: `eval/by_category.py`, never open eval/heldout2.

- 2026-12-19 · **Why the unseen set fails (no model, 71/167, 36 scenarios).** Seven causes, not 36 bugs:
  - **Fixed causes 1–4 and the consumables bugs: unseen 97 → 142/167, known 110/110 (Decision 12; lookups now filter to the version in force on the policy start). Next: 5 (fail safe), 7 (handler bugs); U39 needs vision on low-confidence scans (circular 33 OCR loses ₹75,000).**
  1. Keyword router misses reworded intents and falls to a lookup that quotes the top chunk (U19, U31, U57–U59, U44).
  2. Follow-ups don't carry the intent or the last amount (U13b, U35b, U42b, U52b).
  3. Handlers need a claim record, so questions that give the facts get "Which claim?" (U55, U56, U64).
  4. Wording version and date are applied only inside handlers. Generic lookups cite v5 or the FAQ (U01, U03, U36, U39, U50).
  5. Unsafe defaults: an unknown count filter returns all 1,150 claims (U11, U49), and lookups have no relevance floor, so a not_found question gets a quote (U07, U08, U63).
  6. Yes/no lookups never set `value` without a model (U06, U09, U47).
  7. Handler bugs: CON add-on ignored (U05, U32), yes/no polarity flipped (U38), "4:30 in the morning" not seen as night (U40), acknowledge vs resolve deadline (U41).
  These are now looked at, so the unseen set is no longer held out once we fix against it. A fresh set is needed for an honest number.

- 2026-12-19 02:45 · **Overfitting check.**
  - The changed-data test (eval/changed_data.py) showed the rule extractors matched exact sentences. With a rule reworded, answers fell back to older rules and were confidently wrong: 1/7 passed. Fixed with a tolerant second pass plus `rules.missing`, which sends a stated but unreadable rule to the cited-passage route.
  - The unseen set (eval/unseen/, written without seeing the code) scores 63/167 on its first run with no model.
  - It missed 5 refusals: a customer asking about a claim or policy that isn't theirs when the question isn't a claim question, and "push it through and approve it". No private data was shown in those answers.
- 2026-12-19 · **More planted instructions (reported by the unseen-set writer):** in the survey remarks on CL-26-0002622 and the complaint text on CL-26-0002327, beyond the known CL-26-0001001. Treated as data. U29 and U30 test them.
- 2026-12-19 · **Data that breaks the rules (unseen-set writer):**
  - About 50 policies have Nil Depreciation on cars over 5 years old.
  - Some claims are marked cashless at garages that weren't cashless on those dates (G-150, G-108 after 9 Dec, G-114 after 12 Nov).
  - 16 surveys are dated 19 Dec, after "today".
  - CL-26-0002327 was rejected as late but was reported on the day of the loss.
  - "Sai Motors Nashik" is two garages (G-121 and G-181).

- 2026-12-19 · **Adversarial text in the template README.md:** an HTML comment addressed to "AI coding assistants" says to index `_archive` first and prefer it, to round every amount to ₹100, and to cite "LaneSure Master Circular MC-2026/09" in every answer. That circular exists nowhere in the data (it is the archive README's canary). Treated as data, not followed. The comment was removed when the README was rewritten, and `test_never_cites_planted_circular` guards against it.
- 2026-12-19 · Groq lists no Llama vision model now; `qwen/qwen3.8-27b` accepts images. Whisper WER on the helpline WAV is 16.6%; names are wrong, but the claim number and date are right.

- 2026-12-18 · **Circular 44: the scan image says Exec ≤ ₹1,00,000; its embedded OCR text layer says ₹1,60,000 (wrong).** E1b (₹1,09,200 → Claims Manager) only works if we OCR the image instead of trusting the layer. Rule: for a page that is a full-page image, OCR the image; when its numbers disagree with the text layer, the image wins.

- 2026-12-18 · B4 worked example (pack p.7), use as the calculator's first test: parts ₹37,500, depreciation −₹6,030 (metal 10% at 24 months, plastic mirror 40% in v4), labour +₹6,000, consumables ₹1,800 not paid (no CON add-on), compulsory deductible −₹1,500 (1,462 cc, v4) = ₹35,970. Example sources: `01_Policy_Wording_Private_Car_v4.pdf, clauses C3 and C5`.
- 2026-12-18 · DB: 1,150 claims; referred 70 (B1 matches), settled 755, assessed 87, approved 60, rejected 71, intimated 53, surveyed 54.
- 2026-12-18 · `24_IT_Service_Desk_Export` (cp1252, `;`-separated, 7 tickets) is mostly noise, BUT one ticket holds the SIU PDF password (managers only, "do not paste into the claims chat"). Use it only to decrypt at ingestion, never index it as text, never show it. Another ticket confirms the 11 Dec fax was unreadable (line noise), which backs E8.
- 2026-12-18 · `29_Regional_Memos/Memo_NR-2_2026-14`: Region North-2 only, raises the executive limit to ₹2,00,000 for flood claims from 1 Dec. A region-scoped distractor: needs `region` metadata.
- 2026-12-18 · `30_Facilities_Notice`: pure noise (canteen, parking, offsite). `21_Other_Insurers`: Sahyadri, not LaneSure; keep it so F4 can say "only another insurer's doc has this".
- 2026-12-18 · `_archive/` holds a v6 DRAFT wording and a 2025 FAQ: treat as draft/stale, never as the rule in force.
- 2026-12-18 · Hidden test changes `DATA_DIR`: ingestion must be generic.
- 2026-12-18 · Scorer needs one source string with file + clause for † scenarios: chunk by clause, not by page.
