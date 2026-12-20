# Doc Copilot: answers from your own documents, with sources

A reusable AI copilot that answers staff questions **only from an organisation's own documents** (PDF, Word, Markdown, text), cites the exact file and page or section, says so when the answer isn't there, and is **tested against known answers** before anyone relies on it.

The same engine serves any document-heavy use case: staff handbooks and policies, council local laws and planning guidelines, equipment O&M manuals, standard operating procedures. Swap the documents, rebuild the index, write a test set.

**Built with:** Azure OpenAI (Microsoft Foundry), Azure AI Search (hybrid keyword + vector search), Python, Streamlit.

> The sample documents in `data/docs/` are fictional (Riverbend Facilities is not a real company). Never put client or employer documents in a personal project.

## How it works (RAG)

```
data/docs (PDF, Word, Markdown)
   │  ingest.py: read → split into ~1,000-character chunks → embed → index (with file + page/section)
   ▼
Azure AI Search index
   │  ask.py: find the 6 most relevant chunks (keywords + meaning)
   ▼
gpt-4.1-mini, temperature 0, strict rules → answer with [1] [2] citations, or "I couldn't find this"
   │
   ▼
evaluate.py: 12 known questions → pass/fail score before any demo or change
```

Nothing is trained. Update a document, rerun `ingest.py`, and answers use the new version.

## Answer rules (lessons from the PDM Copilot evaluation)

| Problem seen before | Fix here |
|---|---|
| Invented a "preferred size" the standard never stated | Only facts stated in the sources; no generalising |
| Cited the wrong source for a fact | Numbered sources; cite where each fact came from |
| Missed relevant requirements (e.g. locking, chloride grade) | Must include every relevant condition, limit and approval step |
| Same question, different answers | Temperature 0 |
| No way to know if a change made it better or worse | `evaluate.py` with must-include / must-not-include checks |

## Setup

Uses the same Azure resources as the PDM Copilot (Foundry + AI Search Free tier). It creates a separate index called `doc-copilot`, so both projects can run side by side.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then fill in endpoints, keys and deployment names
```

## Run

```powershell
python src/ingest.py                                   # index everything in data/docs
python src/ask.py "How many days of carer's leave do I get?"
python src/evaluate.py                                 # pass/fail score on 12 test questions
streamlit run src/app.py                               # web page at http://localhost:8501
```

## Make a new demo (e.g. a council local-laws assistant)

1. Create a new folder, e.g. `data/council/`, and put in **publicly available** documents (local laws, planning guidelines, policies) downloaded from a council website.
2. `python src/ingest.py --folder data/council` (this replaces the current index contents).
3. Write `eval/council_questions.json` with 10–15 questions whose answers you have checked in the documents yourself, plus 2 questions the documents don't answer.
4. `python src/evaluate.py --file eval/council_questions.json` and fix problems until it passes.
5. Label any demo: *"Built on publicly available documents. Not affiliated with or endorsed by [the council]."* Don't use the organisation's logo.

## Results

Run `python src/evaluate.py` and record the score here, for example: *12/12 passed on fictional staff policies (handbook, vehicle policy PDF, building access Word document).*
