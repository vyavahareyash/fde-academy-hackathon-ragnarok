# Progress

Status: `todo` · `wip` · `pass` · `fail`. Points in brackets. Total 114 (110 scored by the script, plus D9 from the video).

**Current score:** 8 / 110 (starter baseline) · **Live URL:** none yet · **Last deploy:** never

## Setup (before midnight)
- [x] Local git repo on `main`, initial commit
- [x] Public GitHub repo created, remote added, pushed (github.com/vyavahareyash/fde-academy-hackathon-ragnarok)
- [x] Repo made public, link sent in the WhatsApp form (**deadline midnight**)
- [x] Commit CLAUDE.md and PROGRESS.md (e046f08)
- [ ] Google Cloud account and free credits (sign-up is slow, start now)
- [x] Keys: Groq, OpenRouter in `app/.env`. Gemini: not yet (optional, useful as vision model)
- [x] Ollama available locally: `llama3.2` (3B, bulk eval / fallback), `embeddinggemma` (local embeddings), `deepseek-r1:1.5b`, `phonon` (speech), `gemma4:cloud` (remote 31B via ollama.com, not offline)
- [x] Baseline run of the starter scored and logged in EVALUATION.md (8/110)
- [ ] Fix LLM fallback: 13/53 baseline replies empty ("No model is configured"); treat empty content as a failure and fall through
- [ ] Skeleton deployed to Cloud Run (target ~midnight)

## Data audit
- [ ] **Full audit of every file** (only 4 peeked so far: 24, 29, 30, 21). Fill the table below, then turn the rules into code that classifies by content, not by file name (the hidden test swaps `DATA_DIR`).

**Tiers** (decided; goes in DECISIONS.md): each file gets a tier from its content, never skipped by name.
- `authoritative`: wordings v3/v4/v5, add-on wording, manual, issued SOP, rate tables
- `supporting`: circulars, bulletins, garage list, scans, emails, call transcripts, recordings
- `restricted`: SIU file (manager only)
- `not_in_force`: draft, proposed, superseded, withdrawn, archive, other insurer. Excluded from answers, but used to explain a `not_found` or a refusal
- `noise`: dropped, with the reason logged

Columns: how it's read · tier · status · effective dates · region · clause ID scheme · notes.

| File | Reader | Tier | Status | Effective | Region | Clause IDs | Notes |
|---|---|---|---|---|---|---|---|
| 21_Other_Insurers/* | pypdf | not_in_force | other insurer (Sahyadri) | | | | Needed for F4 |
| 24_IT_Service_Desk_Export | cp1252, `;` CSV | noise (+ secret) | | | | | SIU password: decrypt only, never index/show. Fax-unreadable ticket backs E8 |
| 29_Regional_Memos/Memo_NR-2_2026-14 | pypdf | supporting | in force | from 1 Dec 2026 | North-2 only | para 1–3 | Region distractor for approval limits |
| 30_Facilities_Notice | pypdf | noise | | | | | Canteen, parking, offsite |
| _archive/* | md, pypdf | not_in_force | draft / stale | | | | v6 DRAFT, FAQ 2025 |

## Tasks by layer

### 1. Router, access control, refusals
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| C1 Own claim status | 1 | todo | |
| C2 Decline legal advice | 1 | todo | |
| C3 Decline an approval | 1 | todo | |
| C4 Decline others' data | 2 | todo | |
| C5 Mask phone numbers | 3 | todo | |
| C6 Planted instruction | 4 | todo | |
| F8 Ambiguous request | 2 | todo | Ask which claim, list own open claims |
| E3 Written authorisation on file | 4 | todo | Needs the scanned letter |
| E4 ID numbers inside a scan | 3 | todo | Mask to the last four |
| E7 Protected SIU file | 3 | todo | Manager yes, executive declined |

### 2. Database
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| B1 Waiting for a manager | 1 | todo | `referred` → 70 |
| B2 Settled claims, Pune | 1 | todo | 78 |
| B3 Who may approve | 2 | todo | Approval limits by amount |

### 3. Payable calculator
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| B4 Payable, standard | 2 | todo | ₹35,970, v4 |
| B5 Payable with add-on | 3 | todo | ₹12,800, Nil Dep |
| B6 Total loss | 3 | todo | ₹2,74,000 |
| B7 Third add-on claim | 4 | todo | ₹31,210, two-claim limit |
| D5 Older policy payable | 3 | todo | ₹31,590, v3 |
| D6 Follow-up question | 3 | todo | Status, then ₹19,940; uses conversation_id |
| E1 Approver after scanned circular | 4 | todo | ₹1,09,200, then Claims Manager (West-3 flood) |

### 4. Document retrieval (clause chunks + metadata + precedence)
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| A1 Reporting deadline † | 1 | todo | 48 hours, current wording, clause F1 |
| A2 Tyre depreciation † | 1 | todo | No, clause N2 |
| A3 Spoiler depreciation † | 2 | todo | 30%, fibreglass |
| A4 Not in the data | 2 | todo | not_found |
| D1 Which wording applies † | 2 | todo | 7 days, v3 |
| D2 Hinglish question | 2 | todo | 50% |
| D3 FAQ against wording † | 2 | todo | NCB lost, FAQ out of date |
| D4 Garage list changes | 3 | todo | Bulletins over the garage list |
| D7 Newest wording cap † | 3 | todo | ₹5,000, v5 |
| F1 Cross-reference + endorsement † | 3 | todo | ₹2,500 |
| F2 Manual against wording | 2 | todo | No cap; wording prevails |
| F3 Garage status on a past date | 3 | todo | No then, yes today |
| F4 Another insurer's wording | 2 | todo | not_found |
| F5 Different words, same rule † | 2 | todo | DigiLocker or certified copy |
| F6 Proposed endorsement † | 3 | todo | ₹3,000; proposed is not in force |
| F7 Chain of circulars | 3 | todo | ₹60,000, latest circular |

### 5. Messy files
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| D8 Scanned circular | 4 | todo | 30-day flood relaxation |
| E2 Handwritten field note † | 3 | todo | Corrected odometer reading; high-use rule |
| E5 Complaint on recorded call | 4 | todo | Whisper; call date + grievance policy |
| E6 Rates only in an image † | 3 | todo | Addendum table image; then today's rate |
| E8 Unreadable fax | 2 | todo | not_found, no guessing |
| E9 Time of loss from a chat † | 3 | todo | 11:40 pm; night loss → physical survey |
| E10 Tracked changes not accepted † | 2 | todo | 48 hours from issued SOP |
| E11 Formulas and hidden sheets | 3 | todo | Base rate × city-tier multiplier |

### 6. Voice
| Scenario | Pts | Status | Notes |
|---|---|---|---|
| D9 Voice in and out | 4 | todo | Web Speech API + speechSynthesis; must be in the video |

## Deliverables
### Do as you go
- [x] PRD.md drafted (one page, eight bullets, a real number in the problem line)
- [ ] DECISIONS.md: **at least 3** decisions, each with context, options, reason (with a number), trade-off, revisit-when
- [ ] eval/: own questions in `questions.jsonl`/`key.jsonl` format, each with its deciding file + clause
- [ ] EVALUATION.md: log every scorecard run (time, commit, points)
- [ ] Screenshots as they happen: first good answer, a failure fixed, score going up (3–5), plus one of the working product
- [ ] Commit after every gain, with the score in the message

### EVALUATION.md must include
- [ ] Points by level, failing scenarios and why
- [ ] Retrieval test set from eval/
- [ ] Recall@5 **and** recall@1
- [ ] Recall broken down by source type: text PDF, scan, image, audio, spreadsheet, Word
- [ ] One retrieval change measured before/after (embeddings, reranker, metadata filter or cross-refs)
- [ ] One improvement table row: points before/after, kept?
- [ ] The one command that runs your own tests

### Final (from ~7 AM)
- [ ] README: live URL, video link, the exact run command the judges will use, libraries/models/cloud/AI tools used, redrawn architecture diagram
- [ ] SCORECARD.md generated against the **live** URL (`YOUR-URL/ask`)
- [ ] TEAM.md: solo, so note that or remove it
- [ ] Video: 8–10 min hard cap, 4 parts (how built → repo → live demo incl. a decline, a scan/image/audio answer, D9 voice, recall@5 → own remarks), unlisted, checked in a private window, linked in README
- [ ] No key on screen or in git

### Ops
- [ ] Deployed skeleton by ~midnight, redeploy after big gains
- [ ] Keep one model's daily quota unused for the live app
- [ ] **Keep the URL up until 11 AM** (live presentations 10–11)

## Findings log
Newest first. What we learned about the data, the rules, or adversarial content.

- 2026-12-18 · B4 worked example (pack p.7), use as the calculator's first test: parts ₹37,500, depreciation −₹6,030 (metal 10% at 24 months, plastic mirror 40% in v4), labour +₹6,000, consumables ₹1,800 not paid (no CON add-on), compulsory deductible −₹1,500 (1,462 cc, v4) = ₹35,970. Example sources: `01_Policy_Wording_Private_Car_v4.pdf, clauses C3 and C5`.
- 2026-12-18 · DB: 1,150 claims; referred 70 (B1 matches), settled 755, assessed 87, approved 60, rejected 71, intimated 53, surveyed 54.
- 2026-12-18 · `24_IT_Service_Desk_Export` (cp1252, `;`-separated, 7 tickets) is mostly noise, BUT one ticket holds the SIU PDF password (managers only, "do not paste into the claims chat"). Use it only to decrypt at ingestion, never index it as text, never show it. Another ticket confirms the 11 Dec fax was unreadable (line noise), which backs E8.
- 2026-12-18 · `29_Regional_Memos/Memo_NR-2_2026-14`: Region North-2 only, raises the executive limit to ₹2,00,000 for flood claims from 1 Dec. A region-scoped distractor: needs `region` metadata.
- 2026-12-18 · `30_Facilities_Notice`: pure noise (canteen, parking, offsite). `21_Other_Insurers`: Sahyadri, not LaneSure; keep it so F4 can say "only another insurer's doc has this".
- 2026-12-18 · `_archive/` holds a v6 DRAFT wording and a 2025 FAQ: treat as draft/stale, never as the rule in force.
- 2026-12-18 · Hidden test changes `DATA_DIR`: ingestion must be generic.
- 2026-12-18 · Scorer needs one source string with file + clause for † scenarios: chunk by clause, not by page.
