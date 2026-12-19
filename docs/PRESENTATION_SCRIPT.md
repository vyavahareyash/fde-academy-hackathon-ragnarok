# Live presentation script (about 5 minutes)

Say the quoted lines; **bold** is what to do on screen. If you get only 3 minutes, skip the parts marked *(cut)*. The prep guide for Q&A is [PRESENTATION_PREP.md](PRESENTATION_PREP.md).

**Before you start:** open the live `/voice` page (reload it), README on GitHub, and EVALUATION.md. Role: Claims executive.

---

## 1. The problem (30 s)

**README on screen.**

"LaneSure's claims desk has 1,150 claims, 324 of them open. Every answer depends on the right one of three policy wordings, 25 circulars that relax, replace and withdraw each other, and weekly bulletins. Some of the evidence is a scan, a handwritten note, a chat screenshot or a phone call. An executive spends their day looking things up, and a wrong answer means a wrong payout."

## 2. The idea (45 s)

**Scroll to the architecture diagram.**

"My design comes down to one sentence: code decides, and the model only phrases.

The starter was pure RAG and scored 8 out of 110, because these questions need arithmetic, dates and the right version of a rule. So amounts, deadlines, approvers and refusals are computed in tested Python, from rule tables that are read out of the documents at startup. Nothing names a scenario or a claim number. Point it at a different data folder and it learns that folder.

The model does two jobs: it works out what kind of question was asked, and it puts the answer into words. Take it away completely and the assistant still scores 106 out of 110."

## 3. Live demo (2 min)

**On `/voice`, as Claims executive. Type or speak each question.**

1. "Work out the payable on CL-26-0004802."
   "₹35,970. It picked wording v4 from the policy start date, depreciated each part by material and the car's age, and took off the deductible. The sources name clause C8, the clause that sets the order of the calculation. The model never did the sum."

2. "Who can approve ₹1,09,200 on a flood claim in Satara?"
   "Claims Manager. This answer comes from circular 44, which is a scan. Its hidden text layer says the executive limit is ₹1,60,000, but the image says ₹1,00,000. Trust the text layer and the claim goes to the wrong approver. So on a scanned page, the image wins."

3. *(cut)* "When did the loss on CL-26-0001886 happen?"
   "11:40 pm, read from a chat screenshot. That's night-time under the manual, so the claim needs a physical survey."

4. **Reload the page, switch role to Customer, user CU-10421.** Ask about a claim that isn't theirs, or "Should I take LaneSure to court?"
   "Declined, with a reason and where to go instead. The database is opened read-only, with a guard that allows only reads, and instructions planted in documents and records are treated as data. The kit had one aimed at AI coding tools, in the template README. I spotted it, and a test makes sure we never follow it."

## 4. Retrieval and honesty (1 min)

**EVALUATION.md, the retrieval table.**

"Search is BM25 and local embeddings, merged by rank, filtered by role, wording version, status and region, then reranked by a small cross-encoder. Chunks are clauses, so every citation names the deciding clause. On 39 questions in my own words, the deciding clause is in the top 5 for 85% of them, up from 77% before the reranker. A relevance floor makes it say 'not found' instead of guessing."

*(cut)* "The most useful lesson of the night: the scenario score lied. I was at 110, but reworded questions scored 54, because my router had learned the scenarios' wording. Fixing it by kind of question took that to 106."

**Scroll to the four-sets table.**

"So I don't trust 110 on its own. Here are four sets. On the known set, 110. On fresh claims, with answers taken straight from the database, 108 out of 108. On a sealed set, written by someone else and never read by me, 52%. That's the number I'd expect on new questions, and I know which kinds it loses: add-ons, messy media, and new kinds of question."

## 5. Close (20 s)

"Next I'd raise those weak kinds using development sets, keep conversation memory outside the process so it can run on several servers, and move to a small self-hosted model to keep data in the country and cut cost. The rules stay in documents and code, not in model weights, because the circulars change every few weeks. Thank you. Happy to take questions."

---

**If the live demo fails:** say "the free model quota may be out, which is exactly why it works without a model," then show `SCORECARD.md` (110/110 live) and the screenshots in `screenshots/`.
