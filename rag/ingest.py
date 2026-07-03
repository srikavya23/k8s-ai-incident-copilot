"""
Ingest runbook markdown files into a local Chroma vector store.

Run once whenever you add/edit runbooks:
    python rag/ingest.py
"""

import os
import glob
from dotenv import load_dotenv

from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import MarkdownTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma

load_dotenv()

RUNBOOKS_DIR = os.path.join(os.path.dirname(__file__), "runbooks")
PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_store")


def load_runbooks():
    docs = []
    for path in glob.glob(os.path.join(RUNBOOKS_DIR, "*.md")):
        loader = TextLoader(path)
        docs.extend(loader.load())
    return docs


def main():
    print(f"Loading runbooks from {RUNBOOKS_DIR} ...")
    raw_docs = load_runbooks()
    print(f"Loaded {len(raw_docs)} runbook files.")

    splitter = MarkdownTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(raw_docs)
    print(f"Split into {len(chunks)} chunks.")

    embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=PERSIST_DIR,
    )
    vectorstore.persist()
    print(f"Persisted vector store to {PERSIST_DIR}")


if __name__ == "__main__":
    main()
