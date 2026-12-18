# Decision log

One entry per decision that changed what we built, written when it is made and updated when a test gives it a number. Fields marked *(to measure)* are filled from EVALUATION.md as runs come in.

## Decision 1: A router plus a deterministic core, not pure RAG and not an agent loop
- **Context:** The starter is pure RAG: one model call over BM25 page hits. It scored 8/110: no payable amount, refusal or database answer was right. Many answers need arithmetic, dates, version choice and chains of circulars.
- **Options:**
  - **(A) An agent loop with tools:** 3–6 model calls per question.
  - **(B)** One model call to understand the question, code to compute the answer, and one call to phrase it.
  - **(C) Pure RAG**, improved.
- **Chosen because:** (B) keeps amounts, dates and approvers in tested Python, and needs at most 2 model calls per question, 0 for refusals and rule-decided answers. That fits the free-tier quota of about 100 requests a day per model, and it keeps working with no model at all. **Measured:** pure RAG (the starter) scored 8/110; this design scores 108–110/110 at 0.30–0.40 model calls per question, and 92% of questions need no model call (EVALUATION.md, run log).
- **Trade-off:** Each kind of question needs a handler. Questions outside the known kinds fall back to retrieval plus the model, which is weaker.
- **Revisit when:** Reworded or hidden-test questions often land in the fallback, or a reliable tool-calling model becomes free.

## Decision 2: An in-memory hybrid index over clause-level chunks, no vector database
- **Context:** 660 chunks once documents are cut at clause, section, paragraph, sheet and row level. Cloud Run needs a small image and a fast start.
- **Options:** a vector database (Chroma, pgvector); BM25 only; BM25 plus embeddings in memory, merged with reciprocal rank fusion.
- **Chosen because:**
  - A brute-force dot product over 660 vectors of 384 dimensions takes under a millisecond. Embedding all chunks takes 5.3 s at startup. A vector database would add weight and nothing else.
  - Clause chunks let each source name the deciding clause, which the scorer checks.
  - **Measured** on 39 reworded questions (`python eval/recall.py`):

    | Search | Recall@1 | Recall@5 |
    |---|---|---|
    | BM25 only | 36% | 74% |
    | Hybrid | 51% | 77% |
    | Embeddings only | 46% | 85% |

    Standard RRF (k=60, equal weights) was kept rather than tuned on 39 questions. BM25 still decides exact codes such as "C4A" and "E-07".
- **Trade-off:** It doesn't scale to millions of chunks without a real index.
- **Revisit when:** The corpus grows past about 100,000 chunks, or several services share the index.

## Decision 3: Document tiers and precedence come from content and from the manual's own §2
- **Context:** The data room mixes in-force rules with drafts, tracked changes, withdrawn circulars, a regional memo, another insurer's wording, an archive and noise. The hidden test swaps `DATA_DIR`, so file names can't be trusted.
- **Options:** a list of file names to skip; let the model judge; classify each document from its header text and apply the precedence rules of manual §2.1–2.9.
- **Chosen because:**
  - The manual states the precedence itself, so answers can cite it.
  - Classifying by content survives a changed folder.
  - Each chunk carries its status, region and dates, so retrieval filters before ranking.
- **Trade-off:** Header regexes can miss an unusual new layout. Such a document defaults to `supporting`, never to authoritative.
- **Revisit when:** An ingestion report shows a document classified as `unknown`.

## Decision 4: On a scanned page, the image beats an embedded OCR text layer
- **Context:** Circular 44 is a scan with a text layer. The layer says the executive limit is ₹1,60,000, but the printed image says ₹1,00,000. With the layer, E1b (₹1,09,200) goes to an executive; the right answer is a Claims Manager.
- **Options:** trust any text layer; always re-OCR scans; re-OCR only when the layer looks noisy.
- **Chosen because:** A page that is one full-page image is a scan whatever its text layer says, so we run Tesseract on the image and use its text.
- **Trade-off:** It costs OCR time at first ingestion, which the cache by file hash removes after that.
- **Revisit when:** Tesseract reads a scan worse than its layer, which a confidence comparison would show.

## Decision 5: Nil Depreciation follows add-on clause N4, even where the records say ZD
- **Context:** 102 of 1,012 policies with Nil Depreciation were sold on cars older than 5 years at policy start, which clause N4 excludes.
- **Options:** honour the add-on as recorded; apply N4 and flag the claim.
- **Chosen because:** The wording prevails (manual 2.1). The answer applies depreciation and says the add-on was sold against N4, for a manager to review. This was the user's decision, 18 Dec.
- **Trade-off:** A customer may be told a lower amount than they expect.
- **Revisit when:** LaneSure confirms it honours mis-sold add-ons.

## Decision 6: It works with no model and no network at startup
- **Context:** We don't know whether the hidden test runs on our live URL or on a machine without our keys. Free models also go empty or hit rate limits: 13 of 53 baseline replies were empty.
- **Options:** require a key; degrade gracefully.
- **Chosen because:**
  - Regex slots plus a keyword router replace the first model call.
  - Templated answers replace the second.
  - Refusals, database answers, the calculator and the rules keep scoring.
  - Startup reads only local files; vision and Whisper run in the background, and their results are cached and committed.
  - **Measured:** 106/110 with `LLM_MOCK=1` (no model at all) against 108–110/110 with models. Only A4 and D3 need a model, and both are document judgements.
- **Trade-off:** Degraded answers are terse, and free-text questions outside the known kinds suffer.
- **Revisit when:** A paid model with a quota is available.

## Decision 7: Rule questions search rules only; records of single claims answer only questions about that claim
- **Context:** When Whisper turned the helpline recording into text, its words ("claim", "registration", "LaneSure") put it above manual 3.4 for "I have lost my RC book", and F5 failed.
- **Options:** weight records lower; leave them out of rule searches; split them into smaller chunks.
- **Chosen because:** A call, chat, letter, field note or email is evidence about one claim and never sets a rule (manual 2.1). Rule lookup leaves these document types out unless the question names one. A separate handler reads them through the claim number, behind the role check (an SIU summary goes to managers only, manual 10.3).
- **Trade-off:** A general question about what was said on calls, which names no claim and no record type, won't search the call log.
- **Revisit when:** Questions about patterns across many calls or chats appear.

## Decision 8: Embeddings added after the scenario score said they weren't needed
- **Context:**
  - The embedding model download first stalled, and BM25 with an abbreviation table, the authority prior and rules-only filtering reached 110/110 on the scenarios.
  - A separate retrieval test set of 39 reworded questions then showed recall@1 of only 26% for that search. The misses were paraphrases with no shared word: "financed" vs "financier", "crossed out" vs "struck through", "write-off" vs "constructive total loss".
  - The hidden test rewords questions, so the scenario score was hiding the risk.
- **Options:** keep BM25 and grow the synonym table; add local embeddings with RRF.
- **Chosen because:**
  - Hybrid search with a claim-number filter raised recall@1 from 26% to 51% and recall@5 from 72% to 77%.
  - The model runs locally (fastembed, bge-small, 64 MB, baked into the Docker image), so there is no network call or quota per question.
  - If the model is missing, search falls back to BM25 and the tests still pass (`EMBED=0`).
- **Trade-off:**
  - Startup is about 5 s longer.
  - On the scenarios, local qwen3:4b answered A4 wrongly once it saw the new set of excerpts (108 vs 110). That is a model judgement, not a retrieval miss.
- **Revisit when:** Recall@5 matters more than recall@1. Embeddings alone reach 85% recall@5; a BM25 weight of 0.3 in the fusion gives 82%.

## Decision 9: Vision for photos, Whisper for audio, results committed; the fax stays unreadable
- **Context:**
  - Tesseract read the handwritten odometer as "So sD" at 85% confidence, so its confidence can't detect handwriting.
  - Groq's catalogue has no Llama vision model now; qwen/qwen3.8-27b accepts images.
- **Chosen because:**
  - Every image goes to vision first, with Tesseract as the fallback. Images are few, and the result is cached by file hash.
  - Whisper large-v3-turbo transcribes audio (WER 16.6% against eval/gold; the errors are names, while the claim number and date are right).
  - The fax is not sent to vision: Tesseract confidence is 0.23, and the correct answer is to ask for a clear copy (E8), not to guess at a smudge.
- **Trade-off:** Vision can misread. It is used only for photos, and the source file is always cited so a person can check.
- **Revisit when:** Low-confidence PDF scans with real content appear (for example circular 33's ₹75,000).

## Decision 10: The constructive total loss test uses the full repair cost before depreciation
- **Context:** Clause C7 compares "all parts, consumables and labour before depreciation" with 75% of the IDV. A natural shortcut compares the payable amount, after depreciation and deductibles, which is lower and misses total losses near the line.
- **Options:** test on the net payable; test on the gross estimate as C7 words it.
- **Chosen because:**
  - The wording is explicit, and manual 5.4 says the test runs before deductibles.
  - The calculator sums every item before depreciation, including consumables even when the Consumables add-on is not held, because C7 counts the cost of repair, not what is paid.
  - It then pays the IDV less both deductibles and cites C7 instead of C8 and Schedule A.
  - All 7 calculator scenarios match the key to the rupee (±₹1 allowed).
- **Trade-off:** A claim just over the line becomes a total loss, which then goes to the Head of Claims (circular 44, paragraph 3).
- **Revisit when:** A wording version words C7 differently. The test is read per version through `wording_for(start)`.

## Decision 11: Deployed on AWS Lightsail, not Google Cloud Run
- **Context:** The Google Cloud free credits did not come through. The kit allows any host that runs the Dockerfile. Our AWS account sits in an organisation whose policy denies Lightsail in ap-south-1 and allows ap-southeast-2 (Sydney).
- **Options:** Lightsail container service; EC2 with Docker; Vercel Functions.
- **Chosen because:**
  - Lightsail runs the Dockerfile unchanged as one always-on container with HTTPS, the same setup the local score was measured on.
  - Vercel Functions cannot install Tesseract, and conversation memory lives in the process, so a follow-up (D6) could reach an instance that never saw the first question.
  - Live run: 108/110, p95 2,754 ms, median 1,271 ms from India to Sydney.
- **Trade-off:** About 150 ms more per request than an Indian region, and a monthly bill until the service is deleted. `aws login` credentials don't reach `lightsailctl`; a `credential_process` profile passes them through.
- **Revisit when:** The organisation allows an Indian region, or after 11 AM on 19 Dec (delete the service).

## Decision 12: The model routes every question first; keywords are the fallback
- **Context:** Known set 110/110, but the unseen set (written without seeing the code) scored 97/167 with models. 36 failures came from seven causes; the largest were that the keyword router knew only the known questions' wording, that follow-ups kept the claim but lost the question, and that rule handlers needed a claim record even when the question stated the facts.
- **Options:** widen the keyword lists again; ask the model first for intent plus the facts in the question, with keywords only when no model answers.
- **Chosen because:**
  - Widening keywords is the overfitting itself: each rewording needs a new pattern.
  - One router call returns the intent, a standalone rewrite of a follow-up (from the previous question kept in memory), and typed facts (amount, city, cause, date, time of loss). Approval and survey questions are answered from the stated facts without a claim record.
  - Two signals still beat the model: a question that names a document (fax, letter, chat, recording, SIU) goes to the document reader, and a photo-limit question that states an estimate or time is about that case.
  - Unseen set 97 → 128–130/167 with models; known set stays 110/110 (no model: 106, unchanged).
- **Trade-off:** About one more model call per question, so rate limits matter more. With Groq first, Groq and OpenRouter rate-limited 115 times in one run and each question took 2–6 s; with Gemini Flash-Lite first, ~1–1.4 s.
- **Revisit when:** The live chain rate-limits under the hidden test. Then skip the router call when a keyword matches and there is no previous turn.

## Decision 13: A computed rule beats the model's reading of the excerpts
- **Context:** After the model-first router (Decision 12), the model sometimes sends a question that a rule handler computes exactly to the general lookup. On "what changed in the consumables clause between v4 and v5", Gemini Flash-Lite had both clauses in its excerpts and still called them identical.
- **Options:** trust the model's route; let a keyword match on a rule handler win over the model's "rule_lookup".
- **Chosen because:**
  - The rule handlers (consumables, depreciation, towing, add-on cap, labour rate, time limits) read figures from the documents and compute in Python. Each falls back to the lookup itself when the question lacks what it needs, so the override cannot do worse than the lookup.
  - Photo limit is left out: its handler always answers with a limit, so "how many photographs must a surveyor take?" would get a rupee figure.
  - Unseen 140 → 142/167, known 110/110.
- **Trade-off:** A keyword match on a rule word in a question about something else now reaches that handler first. Its fallback catches most of these, but not every one.
- **Revisit when:** A reworded question lands on a rule handler and gets a confident wrong figure.

## Decision 14: Rerank the top 20 with a small cross-encoder, and use its score as a relevance floor
- **Context:** The deciding clause was in the top 5 for 77% of our retrieval questions; embeddings alone reached 85%, so the hybrid ranking was losing clauses. The lookup also quoted something for every question, even ones the data can't answer.
- **Options:** four fastembed cross-encoders (MiniLM-L-6 80 MB, MiniLM-L-12, Jina tiny, Jina turbo); a 1 GB multilingual reranker (too big for the 2 GB container).
- **Chosen because:**
  - MiniLM-L-6 gives recall@5 85% and recall@1 56% (from 77% / 51%), the best at 5 and the smallest. L-12 is 82% at 5. With 39 questions, 85% against 82% is one question, so size decided.
  - It reads words, not tokens, so the query has shorthand spelt out ("RC (registration certificate)"); without that, F5 lost manual 3.4.
  - Its score separates some unanswerable questions: 0 of 39 answerable score below −9, 7 of 12 unanswerable do. Below −9 the lookup answers not_found without a model call.
- **Trade-off:** English only, so a Hinglish question with no model scores low; ~100 ms more per lookup; the floor rests on 51 questions.
- **Revisit when:** a larger answerable/unanswerable set exists to recalibrate the floor, or the container has room for a multilingual reranker.

## Decision 15: A sealed held-out set decides; sets we read are development sets
- **Context:** Every set we read becomes training data: the unseen set went from 97 to 143/167 this session while being read.
- **Chosen because:** a set nobody reads, scored by category only, is the only number that predicts the hidden test. Payout and lookup keys can come from the database itself, which gives fresh claims with no hand-written keys.
- **How:** eval/heldout2 is scored with `eval/by_category.py` only; eval/db_oracle is regenerated with a new seed for fresh claims. Fixes are made by kind of question, from development sets, and the sealed set is re-scored, never read. Reading it spends it.
- **First result:** sealed 48/92 (52%) against unseen 86%.

## Decision 16: Fix by kind of question from our own development sets, with no models in the loop
- **Context:** The sealed set scored 0 on add-on scope (0/8), new kinds (0/13) and working-day deadlines (0/4), and 4/7 on refusals. We may not read it. All three hosted models hit their rate limits during this work, so model-scored runs were noise.
- **Chosen because:** a development set per weak kind (eval/dev_refusals, eval/dev_addons) shows the failure without spending the sealed set. Where a rule is in the documents, computing it in Python works with or without a model.
- **What changed:**
  - Refusals: a customer is refused for someone else's contact details, a list of other customers, or a fraud/SIU marker on their claim (manual 10.3). Action verbs added (bump, override, process, close, assign, raise, reduce, "approve kar do"). "Update me" is not an action. Dev refusals 21 → 25/25 with models, 22/25 without.
  - Add-ons: the parser filed N5 under Consumables and K2 under Engine Protect, because each heading closes the clause before it. The lookup now gets the named add-on's clauses, plus a database line saying which add-ons a named policy or claim carries. Where the add-on wording sends its limit to another clause (K2 → C4A), the cap handler follows it instead of answering "no cap".
  - Working days: manual 1.29 (Monday to Saturday) is read from the manual. Grievance acknowledgement (2 working days, R2) and survey assignment (manual 4.9: 1 working day in Metro Cities, 2 elsewhere) are computed.
  - Database aggregates: total, average, highest and lowest of estimate, payable or paid, by status, city, cause and amount, plus the combined amount of several named claims. A customer's combined amount includes only claims they may see.
  - "Rs 3 lakh" was read as ₹3; lakh, crore and k are now read.
- **Trade-off:**
  - No public-holiday list exists in the data, so none is skipped (a `shortcut:` comment marks it).
  - The rule that refuses a customer's fraud question needs "my" or a claim number, so "what is fraud?" still passes.
- **Revisit when:** the models are back. Re-score the sealed set by category only.
