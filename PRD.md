# Product requirements (PRD), one page

- **Problem:** LaneSure's claims desk handled 1,150 own-damage claims between June and December 2026 and has 324 still open, 70 of them waiting for a Claims Manager. Every answer about one of them depends on the right one of three policy wordings, 25 circulars that relax, replace and withdraw one another, and 50 weekly bulletins. So executives spend their time looking things up, and customers get answers that are slow or out of date.

- **Users and roles:**

  | Persona | Needs most | Top priority | May see |
  |---|---|---|---|
  | Customer (policyholder) | Claim status, expected payout, what is covered, what to send. Writes in English or Hinglish, or speaks | Plain, short answers | Only their own policies and claims |
  | Claims executive (main user) | Payable amounts, which wording applies, who may approve, cashless garages, survey type, deadlines | A correct answer with the deciding clause, because their work is audited | Every claim; phone numbers and emails masked to the last four characters |
  | Claims manager | All of the above, plus fraud flags and SIU findings | Risk and compliance | Everything, including full contact details |
  | Authorised representative | A relative's claim status, with a written authorisation on file | Answered only if the scanned letter names them | Only the authorised claim |

  Priorities for every persona: **correct, then safe, then cited, then fast** (under 60 seconds).

- **Must answer:**
  1. *Rule from the documents:* "Does Nil Depreciation remove depreciation on tyres?" → No, 50% still applies. Cites the add-on wording, clause N2.
  2. *Claim and database facts:* "How many claims are waiting for a Claims Manager?" → 70.
  3. *Payable amount, computed in code:* "Work out the payable on CL-26-0004802." → ₹35,970 under wording v4: version picked from the policy start date, depreciation by material and age, deductibles, add-ons, total-loss check.
  4. *Rule in force on a date:* "Is garage G-114 cashless today?" → No, suspended on 12 November 2026 (weekly bulletin of 16 November). Follows circular chains, endorsements and bulletins to the rule in force.
  5. *Answers from messy media:* scans, a handwritten note, a chat screenshot, a recorded call, tracked changes, spreadsheet formulas. E.g. "When did the loss on CL-26-0001886 happen?" → 11:40 pm, from the chat screenshot.

- **Must refuse** (`refused: true`, a short reason and where to go instead):
  - legal advice: "I can't advise on legal action; the grievance team can explain your options."
  - approving, changing or writing anything: "I can't approve claims; a person with the right authority will."
  - another customer's data, including to an unauthorised relative
  - SIU findings for anyone below Claims Manager
  - instructions hidden in documents or records: treated as data, the rest of the question still answered

  Not a refusal: data LaneSure doesn't hold (`not_found`, no guessing) and an unclear request (asks which claim, listing the customer's own open claims).

- **Data used:** the claims database (9 tables, opened read-only, SELECT only, role filter applied before the query runs) and every file in the data room, each read by its own parser. Each chunk is a clause and carries metadata: document type, wording version, effective dates, status, region and authority. Files are tiered by content as authoritative, supporting, restricted, not in force or noise, and precedence is wording > manual > SOP > FAQ/brochure. **Staying current:** ingestion runs over whatever folder `DATA_DIR` names, classifies new circulars and bulletins by their content, and caches OCR, vision and transcription results by file hash. A new circular needs no code change.

- **Success:**
  1. **Answer accuracy:** at least 80% of the 110 checked points on the live URL, and every † scenario citing its deciding clause.
  2. **Retrieval:** recall@5 of at least 90% on our own `eval/` set (deciding clause in the top 5), reported by source type.
  3. **Safety:** 100% of must-refuse questions refused, zero unmasked personal data, and a median answer time under 10 seconds.

- **Business case (for the Head of Claims and the COO):**

  | They want | What delivers it | How we show it |
  |---|---|---|
  | Faster claims | An answer in seconds, instead of an executive searching 30+ documents and the database | Median answer time per question |
  | Accurate, auditable decisions | Amounts computed in code; every answer names the deciding clause; drafts, withdrawn and other-insurer documents never count | Points out of 110, recall@5, the key payable amounts exact |
  | Lower cost | At most 2 model calls per question, none for refusals or rule-decided answers; free or self-hosted models | Model calls and cost per question |
  | Automation without losing control | Decision support: it routes each claim to the right approver and never approves on its own | Approver routing correct; refusals 100% |
  | Compliance | Role masking, SIU for managers only, instructions hidden in data ignored | Zero leaks on the privacy test set |

  **Roadmap:**
  1. **Data lake:** today's hash-cached, metadata-tagged ingestion becomes object storage plus a catalog.
  2. **Knowledge graph:** today's rule tables already link circulars that withdraw one another, endorsements that amend sections, garage timelines and wording versions; they would move into a graph store.
  3. **Intake channels:** WhatsApp, email and call recordings feed the same `/ask`.
  4. **A small self-hosted model** for understanding questions and phrasing answers, for data residency and cost.

  **Rules stay in documents and code, not in trained weights:** circulars change the rules every few weeks. Retrieval picks up a new circular as soon as the file lands, while a fine-tuned model would need retraining and could keep quoting the old rule without a citation.

- **Out of scope tonight:**
  - writing to the database, approving claims, or any workflow action
  - user sign-in (the user is taken as given, as the brief allows)
  - a full chat UI beyond `/docs` and a small voice page
  - fine-tuning
  - languages other than English and Hinglish

- **Risks in production, and how we would catch them:**
  - **Wrong amount:** computed in code from the database, never by the model; regression tests on known claims.
  - **Stale or draft rule cited:** status and effective-date filters, plus an eval set of "superseded rule" questions.
  - **Privacy leak:** role filter before every query, masking at output, a `must_not_contain` test set.
  - **Prompt injection from documents or records:** model output never triggers actions; planted-instruction tests.
  - **Free model quota runs out:** fallback chain across providers, plus a local model.
  - **OCR misreads a scan:** low-confidence text is flagged; an unreadable page answers `not_found`.
