"""
Retriever for the runbook knowledge base. Used by the agent to pull in
relevant runbook context before answering an incident question.
"""

import os
from dotenv import load_dotenv

from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma

load_dotenv()

PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_store")

_embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
_vectorstore = Chroma(
    persist_directory=PERSIST_DIR,
    embedding_function=_embeddings,
)


def retrieve_runbook_context(query: str, k: int = 3) -> str:
    """Return the top-k most relevant runbook chunks for a query, formatted
    as a single string ready to drop into an LLM prompt.
    """
    results = _vectorstore.similarity_search(query, k=k)
    if not results:
        return "No relevant runbook entries found."

    formatted = []
    for i, doc in enumerate(results, 1):
        source = os.path.basename(doc.metadata.get("source", "unknown"))
        formatted.append(f"--- Runbook chunk {i} (source: {source}) ---\n{doc.page_content}")
    return "\n\n".join(formatted)


if __name__ == "__main__":
    # quick manual test: python rag/query.py "pod keeps restarting oom"
    import sys
    q = " ".join(sys.argv[1:]) or "pod keeps crashing with out of memory"
    print(retrieve_runbook_context(q))
