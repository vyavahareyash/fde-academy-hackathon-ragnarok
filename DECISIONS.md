# Decision log

One entry per decision that changed what we built, written when it is made and updated when a test gives it a number. Fields marked *(to measure)* are filled from EVALUATION.md as runs come in.

## Decision 1: A router plus a deterministic core, not pure RAG and not an agent loop
- **Context:** The starter is pure RAG: one model call over BM25 page hits. It scored 8/110: no payable amount, refusal or database answer was right. Many answers need arithmetic, dates, version choice and chains of circulars.
- **Options:**
  - **(A) An agent loop with tools:** 3–6 model calls per question.
  - **(B)** One model call to understand the question, code to compute the answer, and one call to phrase it.
  - **(C) Pure RAG**, improved.
- **Chosen because:** (B) keeps amounts, dates and approvers in tested Python, and needs at most 2 model calls per question, 0 for refusals and rule-decided answers. That fits the free-tier quota of about 100 requests a day per model, and it keeps working with no model at all. *(to measure: points and AI calls per question)*
- **Trade-off:** Each kind of question needs a handler. Questions outside the known kinds fall back to retrieval plus the model, which is weaker.
- **Revisit when:** Reworded or hidden-test questions often land in the fallback, or a reliable tool-calling model becomes free.

## Decision 2: An in-memory hybrid index over clause-level chunks, no vector database
- **Context:** About 400 chunks once documents are cut at clause, section, paragraph and sheet level. Cloud Run needs a small image and a fast start.
- **Options:** a vector database (Chroma, pgvector); BM25 only; BM25 plus embeddings in memory, merged with reciprocal rank fusion.
- **Chosen because:**
  - Brute-force search over about 400 vectors takes under a millisecond, so a vector database adds weight and nothing else.
  - Clause chunks let each source name the deciding clause, which the scorer checks.
  - *(to measure: recall@1 and recall@5, BM25 vs hybrid, by source type)*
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
  - *(to measure: points with `LLM_MOCK=1` vs with models)*
- **Trade-off:** Degraded answers are terse, and free-text questions outside the known kinds suffer.
- **Revisit when:** A paid model with a quota is available.

## Decision 7: Rule questions search rules only; records of single claims answer only questions about that claim
- **Context:** When Whisper turned the helpline recording into text, its words ("claim", "registration", "LaneSure") put it above manual 3.4 for "I have lost my RC book", and F5 failed.
- **Options:** weight records lower; leave them out of rule searches; split them into smaller chunks.
- **Chosen because:** A call, chat, letter, field note or email is evidence about one claim and never sets a rule (manual 2.1). Rule lookup leaves these document types out unless the question names one. A separate handler reads them through the claim number, behind the role check (an SIU summary goes to managers only, manual 10.3).
- **Trade-off:** A general question about what was said on calls, which names no claim and no record type, won't search the call log.
- **Revisit when:** Questions about patterns across many calls or chats appear.

## Decision 8: Lexical search plus an authority prior and abbreviation expansion; embeddings deferred
- **Context:** The plan called for BM25 plus bge-small embeddings combined by RRF. The embedding model download stalled at 720 KB of about 67 MB on this network.
- **Options:** wait for the download; ship BM25 with targeted fixes.
- **Chosen because:**
  - Every scenario that failed on retrieval failed on shorthand ("RC book") or on authority (FAQ above wording), not on paraphrase.
  - A 10-entry abbreviation table, the authority prior and rule-only filtering fixed all of them: 110/110 locally.
  - No model downloads at startup, so a cold start stays fast and needs no network.
- **Trade-off:** Paraphrases with no shared word (synonyms beyond the table) can miss.
- **Revisit when:** A reworded hidden question misses on retrieval. Then add dense retrieval with RRF k=60.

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
