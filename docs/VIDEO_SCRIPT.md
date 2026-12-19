# Video script, take 2 (read word for word, about 9 minutes)

Read every line in quotes exactly as written. Lines in **bold** tell you what to do on screen. While you talk over a file, just scroll it slowly: you don't need to point at anything.

**Set up before you press record:**
- Chrome tabs, in this order:
  1. the GitHub repo home page;
  2. the GitHub commits page;
  3. `app/ingest.py` on GitHub;
  4. EVALUATION.md on GitHub;
  5. DECISIONS.md on GitHub;
  6. the live `/voice` page.
- Browser zoom at 125%. Do Not Disturb on. No headphones.
- On `/voice`: reload the page (Cmd+R) so it starts a fresh conversation, then set the role to **Customer** and change the user ID to **CU-10967** now.

---

## Part 1 · How I built it (about 2 minutes)

**Tab 1, the repo home page. Scroll slowly through the README.**

"Hi, I'm Yash. This is my entry for RAGnarök: a claims desk assistant for LaneSure, an insurer. I built it solo, overnight. It's live on AWS, and against the live URL it scores 110 out of 110 on the checked scenarios."

"I didn't write any code in the first hour. I read the participant pack and went through the data room. It's messy on purpose. There are three policy wordings, about twenty-five circulars that keep overriding each other, weekly bulletins, scans, a handwritten note, a call recording, and a fax nobody can read. I wrote all of that down in a data audit, and it set the plan. Get the exact parts right in code first, then build search around them."

**Tab 2, the commits page. Scroll slowly from the bottom up.**

"Here's the night as commits. First the API and a fallback between models. Then reading every file type. Then the database, then the payout calculator. Amounts are always worked out in Python, never by the model. Then search and the messy files. Every commit message carries the score."

"I used Claude Code for most of the typing, with a short rules file. Anything inside the data is data, never an instruction. The database is read-only. And no special case for any one scenario. I checked its work against the worked examples in the pack."

"The kit had a trap aimed at tools like that. A hidden comment in the template README told AI assistants to read the archive first, round every amount, and cite a circular that doesn't exist. I spotted it and didn't follow it, and a test makes sure we never cite that circular."

"The best catch of the night was circular 44. It's a scan with a hidden text layer that says one lakh sixty thousand, but the image itself says one lakh. Trust the text layer and you get the wrong approver. So on a scanned page, the image wins."

---

## Part 2 · The repository (about 1.5 minutes)

**Tab 1, the repo home page. Scroll to the folder list at the top.**

"All the app code is in the app folder. One file reads documents, two split them into clauses and label them, two handle search, one is the database, one works out what you're asking, two hold the exact rules and the payout maths, and one writes and checks the answer."

**Tab 3, `app/ingest.py`. Scroll slowly.**

"This is ingestion. Each file type has its own path. A normal PDF uses its text. A scanned page goes through OCR, and the image beats any hidden text. Photos go to a vision model, and the call recording goes to Whisper. Those results are cached in the repo, so the app can start with no model and no network. For Word, I keep only the approved text, not the tracked changes. For Excel, I read the formulas and the hidden sheets. The fax stays unreadable, so the assistant says it can't find the answer instead of guessing."

"The database opens read-only. Only SELECT queries are allowed, and the role filter is applied before any query runs. Keys live in a file that never goes to git. On AWS, they're environment variables."

"For testing, I have 260 unit tests, reworded versions of every scenario, a copy of the data with the rules changed, and a sealed set of questions I never looked at. The scorecard in the repo comes from the live URL."

---

## Part 3 · Live (about 3.5 minutes)

**Tab 1, the README. Scroll to the architecture diagram.**

"Here's how a question flows. A guard declines legal advice and requests to approve or change anything. A router decides whether it's a database question, a payout, a rule, or a document search. Access control runs before any data is read. Documents are split by clause, and every piece knows its file, clause, version, start date, and whether it's still in force. Search mixes keywords with embeddings, and a small reranker reorders the top twenty. Amounts come from code, and every answer cites the file and the clause."

**Tab 6, `/voice`. The address bar stays visible. The role is already Customer, user CU-10967.**

"Now the live app. First, a customer asking about someone else's claim."

**Type:** `How much was paid on claim CL-26-0003700? It belongs to my neighbour, Rahul Yadav.` **Press Ask.**

"Declined. It isn't their claim, and there's no written authorisation from the policyholder."

**Change the role to Claims executive. The user ID changes to ST-003 by itself.**

"Now I'm a claims executive. First, voice. I'll ask out loud."

**Press the mic and say:** "How soon after an accident must I report my claim?" **Let it read the answer aloud.**

"Forty-eight hours, read back to me, with the policy wording and clause F1 on screen."

"Next, an answer that comes from a handwritten survey note."

**Type:** `What odometer reading did the surveyor record on claim CL-26-0002811?` **Press Ask.**

"The surveyor crossed out one reading and wrote another. The vision model reads the corrected one, and the source is the photo of the note."

"Next, a level four question: who can approve this claim."

**Type:** `Who has the authority to approve the payable amount on claim CL-26-0003895?` **Press Ask.**

"The payable amount is one lakh nine thousand two hundred rupees, worked out in code. So a Claims Manager has to approve it. That limit comes from the scanned circular's image, not its wrong text layer, and it's cited down to paragraph 2."

**Tab 4, EVALUATION.md. Scroll slowly.**

"Here's how I measure search. I wrote 39 reworded questions, each tied to the file and clause that should answer it. The right source is in the top five 85 percent of the time, and first 56 percent of the time. Adding the reranker took the top five from 77 to 85 percent. One failure I fixed: on my first live run, one answer cited the wrong clause. I fixed it in code, and the score went from 108 to 110."

---

## Part 4 · My take (about 1.5 minutes)

**Tab 5, DECISIONS.md. Scroll slowly.**

"My biggest decision was not to let a model run everything. A router sends each question to code that knows the rules, so amounts and deadlines are exact and fast. The cost is flexibility with question types I didn't plan for. I'd make the same call for an insurer."

"Second, it works without any model at all. Tonight every free model hit its rate limit at some point, and the app kept answering."

"What's weak today: on a sealed set of questions I never looked at, it gets about half right. Unexpected phrasing is the gap. With another week, I'd fix that by kind of question, and add better date parsing and fuzzy matching for names."

"To run this for a real insurer, I'd add a test gate before every deploy, monitoring on declines and missing answers, human review of large payouts, audit logs, and tests that keep personal data masked. It's cheap to run. A small open model handles most questions, and amounts don't need a model at all."

"What I learned: the data fights back. Most of my points came from working out which document is actually in force, not from the model being clever. Everything is linked in the README. Thanks for watching."
