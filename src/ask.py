"""Step 2: ask a question and get an answer from your documents only, with citations.

Answer rules (fixes the problems found in the PDM Copilot evaluation):
- only facts stated in the sources; no generalising or invented preferences
- every factual sentence cites its numbered source
- include every relevant condition, limit and approval step
- say "I couldn't find this in the documents." when the answer isn't there
- temperature 0, so the same question gives the same answer

Run:  python src/ask.py "How many days of carer's leave do I get?"
"""
import sys

from common import CHAT_DEPLOYMENT, embed, openai_client, search_client

NOT_FOUND = "I couldn't find this in the documents."

SYSTEM_PROMPT = f"""You answer staff questions using ONLY the numbered sources provided.
Rules:
1. Use only facts that are stated in the sources. Do not generalise, choose a preference
   the sources do not state, or add outside knowledge.
2. End every sentence that states a fact with the number of its source, like [1] or [2][3].
   Cite the source the fact actually came from.
3. Include every condition, limit, deadline, evidence requirement and approval step, and any step the person must complete first (forms, checklists, notifications), in the
   sources that is relevant to the question.
4. If the sources do not answer the question, reply exactly: "{NOT_FOUND}" If a source
   names a contact for that topic, add who to ask.
5. Be concise. Use short bullet points when there are several requirements. 6. If the sources say the person must do something before or as part of what they asked about (a form, checklist, approval or notification), include it even if the question did not ask."""


def retrieve(question, client, top=6):
    from azure.search.documents.models import VectorizedQuery

    vector = embed([question], client)[0]
    results = search_client().search(
        search_text=question,
        vector_queries=[VectorizedQuery(vector=vector, k_nearest_neighbors=top,
                                        fields="content_vector")],
        top=top, select=["source", "location", "content"],
    )
    return [{"source": r["source"], "location": r["location"], "content": r["content"]}
            for r in results]


def ask(question, top=6):
    """Returns (answer, sources). sources[i] is the source cited as [i+1]."""
    client = openai_client()
    sources = retrieve(question, client, top)
    numbered = "\n\n".join(f"[{i}] ({s['source']}, {s['location']})\n{s['content']}"
                           for i, s in enumerate(sources, start=1))
    response = client.chat.completions.create(
        model=CHAT_DEPLOYMENT,
        temperature=0,
        messages=[{"role": "system", "content": SYSTEM_PROMPT},
                  {"role": "user", "content": f"Sources:\n{numbered}\n\nQuestion: {question}"}],
    )
    return response.choices[0].message.content.strip(), sources


def main():
    question = " ".join(sys.argv[1:]) or "How many days of carer's leave do I get?"
    answer, sources = ask(question)
    print(f"\nQ: {question}\n\n{answer}\n\nSources:")
    for i, s in enumerate(sources, start=1):
        print(f"  [{i}] {s['source']}, {s['location']}")


if __name__ == "__main__":
    main()


