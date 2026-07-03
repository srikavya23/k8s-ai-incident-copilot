"""
Incident-response agent: combines
  1. Live cluster tools served by the MCP server (mcp_server/k8s_mcp_server.py)
  2. A RAG retriever tool over your runbook knowledge base
into a single LangGraph ReAct agent that can diagnose Kubernetes incidents.

Run:
    python agent/agent.py "why is checkout-service crashlooping?"
"""

import asyncio
import os
import sys

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

# Make sibling rag/ package importable
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from rag.query import retrieve_runbook_context  # noqa: E402

load_dotenv()

MCP_SERVER_PATH = os.path.join(
    os.path.dirname(__file__), "..", "mcp_server", "k8s_mcp_server.py"
)

SYSTEM_PROMPT = """You are a Kubernetes incident-response copilot.

When a user asks about an incident:
1. Use the search_runbooks tool first to check if there's a known pattern
   matching the symptoms.
2. Use the cluster tools (list_pods, get_pod_logs, get_pod_events,
   get_pod_describe_summary, get_recent_alerts, query_prometheus) to gather
   live evidence from the actual cluster.
3. Cross-reference the runbook guidance against what you actually observe
   in the cluster before concluding.
4. Give a clear, structured answer: Root Cause, Evidence, Recommended Fix.
   Cite which runbook (if any) you used.

Never guess at a root cause without checking at least one live cluster tool.
"""


@tool
def search_runbooks(query: str) -> str:
    """Search the internal runbook knowledge base for guidance matching
    a described Kubernetes incident or symptom.

    Args:
        query: A description of the symptom, e.g. "pod restarting with
            OOMKilled" or "503 errors between services".
    """
    return retrieve_runbook_context(query)


async def build_agent():
    mcp_client = MultiServerMCPClient(
        {
            "k8s-cluster": {
                "command": "python",
                "args": [MCP_SERVER_PATH],
                "transport": "stdio",
            }
        }
    )
    mcp_tools = await mcp_client.get_tools()
    all_tools = mcp_tools + [search_runbooks]

    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    agent = create_react_agent(llm, all_tools, prompt=SYSTEM_PROMPT)
    return agent


async def ask(question: str) -> str:
    agent = await build_agent()
    result = await agent.ainvoke({"messages": [("user", question)]})
    final_message = result["messages"][-1]
    return final_message.content


def main():
    if len(sys.argv) < 2:
        print('Usage: python agent/agent.py "your incident question"')
        sys.exit(1)
    question = " ".join(sys.argv[1:])
    answer = asyncio.run(ask(question))
    print(answer)


if __name__ == "__main__":
    main()
