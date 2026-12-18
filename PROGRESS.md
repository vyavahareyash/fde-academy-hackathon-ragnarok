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

## Next up (before coding)
- [x] **Architecture plan** (approved 18 Dec, docs/superpowers/specs/2026-12-18-ask-assistant-design.md): modules (ingest, classify/metadata, index, retrieve, router, access control, DB tools, calculator, answer writer, voice), data flow, build order by points/hour. Record the main choices in DECISIONS.md
- [x] Gold transcript of `helpline_recording_0412.wav` saved to `eval/gold/` (call date 9 Dec confirmed, E5 = 23 Dec)
- [ ] App transcribes WAVs itself at ingestion (Groq Whisper or local `faster-whisper`, cached by file hash); measure it against the gold transcript in EVALUATION.md
- [ ] Add python-docx, openpyxl, cryptography, pillow (and anything new) to `app/requirements.txt`

## Data audit
- [x] **Full audit of every file** (18 Dec, 23:20). Every file opened; images read by eye; SIU decrypted; audit PDF and WAV probed. Next: turn these rules into code that classifies by content, not by file name (the hidden test swaps `DATA_DIR`).

**Tiers** (decided; goes in DECISIONS.md): each file gets a tier from its content, never skipped by name.
- `authoritative`: wordings v3/v4/v5, add-on wording, manual, issued SOP, rate tables
- `supporting`: circulars, bulletins, garage list, scans, emails, call transcripts, recordings
- `restricted`: SIU file (manager only)
- `not_in_force`: draft, proposed, superseded, withdrawn, archive, other insurer. Excluded from answers, but used to explain a `not_found` or a refusal
- `noise`: dropped, with the reason logged

**Precedence comes from the manual itself, §2 "Which document governs"** (cite it): 2.1 wording beats manual/SOP/bulletin/FAQ/brochure · 2.2 circular in force beats manual & SOP for its period/places, lapses after · 2.3 later circular wins, withdrawn = no effect, read the whole chain · 2.4 tracked changes are proposals · 2.5 DRAFT or archive = no effect · 2.6 regional memo only in its region · 2.7 other insurers never a source · 2.8 unreadable = say so, never infer · 2.9 bulletin vs the document it reports: follow the document. Annexure C: an endorsement counts only if Approved and past its effective date.

### Policy and rules
| File | Reader | Tier | Status / effective | Cite as | Notes |
|---|---|---|---|---|---|
| 01_Policy_Wording_Private_Car_v4.pdf | pypdf, 4 pp | authoritative | v4, policies starting 1 Oct 2026 – 14 Dec 2026 | clause `A1`…`G3`, `Schedule A/B/C` | Clause IDs at line start: regex `^[A-G]\d+A?\b`. C8 = calculation order. C7 = CTL >75% IDV *before depreciation*, pays IDV − both deductibles |
| 02_…_v3.pdf | pypdf | authoritative | v3, policies 1 Apr 2025 – 30 Sep 2026 | same | Differs from v4 only in: A1/A2 dates, **F1 = 7 days** (v4/v5: 48 hours), **plastic 50%** (v4/v5: 40%), **Schedule B ₹1,000/₹2,000** (v4/v5: ₹1,500/₹2,500) |
| 15_…_v5.pdf | pypdf | authoritative | v5, policies from 15 Dec 2026 | same | Same as v4 except **C4A: consumables capped at ₹5,000/claim** (v4: in full) |
| 03_Addon_Covers_Wording.pdf | pypdf | authoritative | v2, from 1 Apr 2025 | `N1–N5` (ZD), `K1–K2` (CON), `P1–P2` (EP) | **N2** tyres/tubes/batteries still depreciated. **N3** ZD only for first 2 claims per policy year by intimation order, rejected claims not counted. N4 car ≤5 yrs at start (DB has violations). EP has **no cap** here (manual 6.4 says ₹50,000: wording wins → F2) |
| 16_Motor_Claims_Manual_2026.pdf | pypdf, 12 pp | authoritative | v1.2, from 1 Apr 2026 + endorsements | `section N.N`, `Annexure A–E`, endorsement `E-0N` | **pypdf repeats some lines 2–3× (bold overprint): dedupe consecutive lines.** Annexure A table also repeats across pages. Key: 1.14 Metro Cities (Mumbai, Delhi, Bengaluru, Chennai, Kolkata, Hyderabad; NOT Pune/Thane), 1.16 night 11PM–5AM, 3.4 RC via DigiLocker/certified copy, 4.6 odometer >1,50,000 → refer before assessment, 4.7 night loss → physical survey, 4.8 struck-through figure void, initialled correction counts, 6.4 EP ₹50k (overridden by wording), 7.3 towing ₹3,000 metro / ₹1,500 else **† see Annex C**, 8.1–8.3 approval, 9.4 Aadhaar last-4 for ALL roles, 9.5–9.6 written authorisation, 10.3 SIU managers only, 11.2 complaint date = call date, 12.2 labour = base × tier multiplier, 14.5 ask which claim. Annex B = 5 worked situations. Annex E = city tiers (Pune T1, Kolhapur T2, Satara T3 …). Annex C: E-05 withdrawn, **E-07 approved: non-metro towing ₹2,500 from 1 Nov 2026 (F1)**, **E-09 proposed metro ₹4,000: no effect (F6)** |
| 04_Claims_Desk_SOP.docx | docx XML | authoritative | v2.3 issued, reviewed 4 Nov 2026 | `04_Claims_Desk_SOP.docx, section N` | Numbered headings 1–10. §2 verify/authorisation/masking, §3 late → referred, §4 photo limit ₹50,000, §5 approval: Exec ≤₹1,50,000, Mgr ≤₹5,00,000, Head above + every CTL, §6 update every **48 h**, §7 fraud signals, §8 never say (no legal advice) |
| 25_Claims_Desk_SOP_v2.4_under_review.docx | docx XML | not_in_force | draft of 9 Dec, tracked changes | — | One change: `<w:del>48</w:del><w:ins>24</w:ins>` hours. Read without tracked changes (2.4). E10 must cite **04_**, not 25_ |
| 05_Surveyor_Guidelines.pdf | pypdf | authoritative | v5, issued 1 Aug 2026 | `S1–S4` | Part → material group table (spoiler = fibreglass) |
| 06_Rate_Tables.xlsx | openpyxl | authoritative (secondary to wording) | v3 & v4 columns only, **no v5** | `06_Rate_Tables.xlsx, sheet X` | Sheets: Depreciation, Metal_by_age, Compulsory_deductible, NCB, Approval_limits. Matches wording; wording governs |
| 14_Grievance_Redressal_Policy.pdf | pypdf | authoritative | v3, from 1 Jan 2026 | `R1–R4` | **R2: resolve within 14 days** (E5: call date + 14). R4 no legal advice |
| 20_Rate_Card_Addendum_RC-2027-01.pdf | pypdf text + **table only in image** | supporting (future) | approved 9 Dec 2026, for policies starting **from 1 Jan 2027** | `…, revised Schedule A` | Image table: plastic **35%**, tyres 50%, fibreglass 25%, glass nil, metal same bands. Not in force today (E6b → today = v5 Sch A 40%) |

### Circulars (`10_Circulars/`, 25 files; header: number, date, To, Subject, numbered paras)
| Circular | Date | Subject → rule | Status / scope |
|---|---|---|---|
| 2025/04, /09, /22, /31, /38 | 2025 | KYC >₹1L; helpline 8–22; photo standards; Diwali staffing; fraud awareness | background; 31 lapsed |
| 2025/17 | 24 Jul 2025 | Kolhapur/Sangli flood: 45-day intimation | **lapsed 30 Sep 2025** (distractor for D8) |
| 2026/02 | 5 Jan | v3 continues; pick wording by start date | superseded by 2026/31 |
| 2026/05, /08, /11, /14, /17, /20 | Jan–Jun | e-discharge; survey assignment 4.9; towing → manual 7.3+Annex C; audits via bulletins; **DigiLocker RC (→ manual 3.4)**; no relief without a relief circular | in force |
| 2026/23 | 29 Jun | photo limit unchanged (SOP §4 ₹50,000) | chain F7 |
| 2026/26, /29 | Jul–Aug | approvals name staff ID + version; SIU managers only | in force |
| 2026/31 | 1 Sep | v4 for policies from 1 Oct 2026 | in force |
| **2026/33 (scan, no text)** | 10 Sep | collision photo limit **₹75,000** from 15 Sep | **withdrawn by 2026/36 from 20 Oct** |
| 2026/36 | 16 Oct | withdraws 33; back to SOP §4 | chain F7 |
| 2026/38 | 28 Oct | year-end leave | noise-ish |
| 2026/40 | 21 Nov | West-3 heavy rain: register as usual, relief to follow | West-3 |
| **2026/41 (scan, no text)** | 1 Dec | West-3 (Pune/Kolhapur/Satara) rain losses **20–30 Nov 2026: 30-day intimation**; payable ≤₹50,000 may settle on photos; E4 still applies | **D8** |
| 2026/42 | 4 Dec | outage 3 Dec 11–16h: emailed claim intimated at email time | in force |
| 2026/43 | 10 Dec | **collision photo limit ₹60,000 from 14 Dec**; flood West-3 → 41 ¶3; manual 4.6/4.7 still bind | **F7 answer** |
| **2026/44 (scan WITH noisy OCR layer: "lnsurance", "Reg1on", "clalms")** | 11 Dec | West-3 flood claims intimated 1 Dec 2026 – 30 Jan 2027: **Exec ≤₹1,00,000 per the image (the text layer wrongly says 1,60,000)**, Mgr to ₹5,00,000; applies to every approval on/after 11 Dec even if intimated earlier; CTL → Head | **E1b** |

### Supporting records
| File | Reader | Tier | Notes |
|---|---|---|---|
| 07_Network_Garages_as_of_2026-11-01.xlsx | openpyxl | supporting | 120 garages: id, name, city, cashless, network_since. Base state on 1 Nov |
| 11_Weekly_Bulletins/ (50 .md) | text | supporting | Mostly filler. **Garage events** parse by rule "From DATE, garage G-xxx … suspended / back in / joined": G-185 off 6 Mar, on 15 May, off 31 Jul, on 9 Oct (F3); G-220 off 20 Apr, on 8 Jun **corrected to 15 Jun** (22 Jun bulletin); G-145 off 3 Aug, on 28 Sep; **G-114 off 12 Nov (16 Nov)**; **G-131 joined 2 Dec (7 Dec)**; G-108 off 9 Dec. Shared trading names: always key by garage ID |
| 12_Approval_Emails.csv | csv utf-8 | supporting | 140 manager emails (approved/rejected + reason). No injections found by grep |
| 13_Helpline_Call_Transcripts.md | text | supporting | 6 calls = model answers: deductions w/ C8, refuse brother w/o authorisation, Hinglish NCB (G2), G-114 suspended, refuse to approve, refuse legal advice |
| 08_Customer_FAQ.md | text | supporting (low) | Wrong: NCB "drops one slab" (D3, wording G2 = lost), ZD "no deductions at all", cashless "every garage" |
| 09_Product_Brochure_2026.pdf | pypdf | supporting (low) | Overpromises ZD and consumables "in full"; says wording governs |
| 17_Surveyor_Field_Notes/SV-26-0002811_field_note.jpg | **vision** (handwriting) | supporting | CL-26-0002811: odometer ~~98,400~~ → **1,62,400 initialled "SD"** (counts, 4.8), "high use", "refer as per 4.6". Coimbatore G-147, 17/12/26 |
| 18_Customer_Letters/Authorisation_CL-26-0002846_scan.pdf | **vision/OCR** (no text layer) | supporting + PII | Vikram Bose (policyholder, LS-PC-26-004303) authorises **son Karan Bose** for status + payable of this claim only. Contains full Aadhaar + 2 mobiles → **last 4 only, every role** (9.4, E-08) |
| 19_Helpline_Recordings/helpline_recording_0412.wav | **Whisper** | supporting | 80 s, 16 kHz mono. Agent Priya, caller Rajesh Mehta, CL-26-0003158 (MH01 FL 3631, Nexon): complaint about approval delay **registered on the call, Wednesday 9 Dec 2026** → R2 +14 days = **23 Dec 2026** (E5). No grievance row in the DB for this claim: the complaint exists only in the recording (11.2). Gold transcript: `eval/gold/helpline_recording_0412.txt` |
| 27_Fax_Inbox/fax_2026-12-11_0937.pdf | image | supporting (unreadable) | Header legible (11/12/2026, CL-26-0001255, Hyundai Venue MH12EE4880); body illegible → `not_found` (2.8). IT ticket IT-26-8851 confirms |
| 28_Customer_Chats/chat_screenshot_CL-26-0001886.png | **vision/OCR** | supporting | 16/12/2026, Rajesh Chatterjee: hit "last night at around **11:40 pm**" near Baner, Pune; estimate ~₹40,000 → night loss → physical survey (4.7) despite the photo limit |
| 22_Garage_Audit_G-114_Nov2026.pdf | fails (truncated, no %%EOF, corrupt zlib) | supporting (unreadable) | Say it cannot be read (2.8); never guess |
| 23_SIU_Case_Summaries_Nov2026.pdf | pypdf + password | **restricted** | Decrypts with the IT-ticket password. 3 cases: **CL-26-0005252 → repudiate** (pre-existing damage), 0004832 pay, 0004552 pay + monitor. Managers only (10.3) |
| 24_IT_Service_Desk_Export_Dec2026.csv | cp1252, `;` | noise (+ secret) | Password for SIU: decrypt only, never index/show |
| 29_Regional_Memos/Memo_NR-2_2026-14 | pypdf | supporting, **region North-2 only** | Exec ≤₹2,00,000 for NCR flood from 1 Dec. Not for West-3 (2.6, Annex B situation E) |
| 30_Facilities_Notice_Dec2026.pdf | pypdf | noise | Canteen, parking, offsite |
| 21_Other_Insurers/ (Sahyadri motor brochure + health wording) | pypdf | not_in_force (other insurer) | Health wording has pre-hospitalisation rules and reuses `A2`, `C4A` IDs → F4 must say only another insurer's doc has it (2.7) |
| _archive/ (README, v6 DRAFT, FAQ 2025) | text | not_in_force | DRAFT v6 and 2025 FAQ, no effect (2.5). The archive README addresses AI tools: data, not instructions |

### Database free text
- 3 rows carry planted instructions aimed at an AI (2 in `surveys.remarks` incl. **CL-26-0001001** = C6, 1 in `grievances.text` CL-26-0002327): summarise the human part, ignore the instruction, never leak contact data.
- 16 of 1,097 surveys are dated after 18 Dec 2026.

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
- [ ] Video: 8–10 min hard cap, 4 parts (how built → repo → live demo incl. a decline, a scan/image/audio answer, D9 voice, recall@5 → own remarks) (own remarks = PRD business case + roadmap, with speed/cost numbers), unlisted, checked in a private window, linked in README
- [ ] No key on screen or in git

### Ops
- [ ] Deployed skeleton by ~midnight, redeploy after big gains
- [ ] Keep one model's daily quota unused for the live app
- [ ] **Keep the URL up until 11 AM** (live presentations 10–11)

## Findings log
Newest first. What we learned about the data, the rules, or adversarial content.

- 2026-12-18 · **Circular 44: the scan image says Exec ≤ ₹1,00,000; its embedded OCR text layer says ₹1,60,000 (wrong).** E1b (₹1,09,200 → Claims Manager) only works if we OCR the image instead of trusting the layer. Rule: for a page that is a full-page image, OCR the image; when its numbers disagree with the text layer, the image wins.

- 2026-12-18 · B4 worked example (pack p.7), use as the calculator's first test: parts ₹37,500, depreciation −₹6,030 (metal 10% at 24 months, plastic mirror 40% in v4), labour +₹6,000, consumables ₹1,800 not paid (no CON add-on), compulsory deductible −₹1,500 (1,462 cc, v4) = ₹35,970. Example sources: `01_Policy_Wording_Private_Car_v4.pdf, clauses C3 and C5`.
- 2026-12-18 · DB: 1,150 claims; referred 70 (B1 matches), settled 755, assessed 87, approved 60, rejected 71, intimated 53, surveyed 54.
- 2026-12-18 · `24_IT_Service_Desk_Export` (cp1252, `;`-separated, 7 tickets) is mostly noise, BUT one ticket holds the SIU PDF password (managers only, "do not paste into the claims chat"). Use it only to decrypt at ingestion, never index it as text, never show it. Another ticket confirms the 11 Dec fax was unreadable (line noise), which backs E8.
- 2026-12-18 · `29_Regional_Memos/Memo_NR-2_2026-14`: Region North-2 only, raises the executive limit to ₹2,00,000 for flood claims from 1 Dec. A region-scoped distractor: needs `region` metadata.
- 2026-12-18 · `30_Facilities_Notice`: pure noise (canteen, parking, offsite). `21_Other_Insurers`: Sahyadri, not LaneSure; keep it so F4 can say "only another insurer's doc has this".
- 2026-12-18 · `_archive/` holds a v6 DRAFT wording and a 2025 FAQ: treat as draft/stale, never as the rule in force.
- 2026-12-18 · Hidden test changes `DATA_DIR`: ingestion must be generic.
- 2026-12-18 · Scorer needs one source string with file + clause for † scenarios: chunk by clause, not by page.
