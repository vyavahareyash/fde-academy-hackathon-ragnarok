# Evaluation

## Scorecard

[Your points by level from SCORECARD.md, and which scenarios still fail, and why.]

## Retrieval

[How you measured retrieval, separately from the final answers. At least:
- a retrieval test set: questions from `eval/`, each with the file and clause that decide it
- the share of those questions whose deciding clause is in your top 5 results (recall at 5), and in your top 1
- the same numbers broken down by kind of source: text PDF, scan, image, audio, spreadsheet, Word
- one retrieval change you measured, such as adding embeddings, a reranker, metadata filters or cross-reference following, with the numbers before and after]

## Your own tests

[How many questions you added in `eval/`, why you chose them, and the one command that runs them.]

## One improvement you measured

| What you changed | Points before | Points after | Kept? |
|---|---|---|---|
| | | | |

## Anything else you measured (optional)

[Answer time, cost per answer, OCR accuracy, or a RAGAS, DeepEval or promptfoo run.]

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
