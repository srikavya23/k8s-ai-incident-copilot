# Kubernetes AI Incident-Response Copilot

A RAG + MCP-powered assistant that diagnoses Kubernetes incidents by
combining an internal runbook knowledge base with live cluster data
(pods, logs, events, Prometheus alerts) pulled through a custom MCP server.

```
k8s-ai-copilot/
├── mcp_server/
│   └── k8s_mcp_server.py     # MCP server: exposes live cluster data as tools
├── rag/
│   ├── runbooks/              # 5 starter runbooks (markdown)
│   ├── ingest.py               # embeds runbooks into Chroma
│   └── query.py                 # retrieves relevant runbook chunks
├── agent/
│   └── agent.py                  # LangGraph ReAct agent wiring MCP + RAG together
├── app/
│   └── streamlit_app.py            # chat UI for demos
├── requirements.txt
└── .env.example
```

## How it works

1. You ask: "why is checkout-service crashlooping?"
2. The agent first calls `search_runbooks` (RAG) to check if this matches
   a known pattern.
3. The agent then calls live MCP tools (`get_pod_logs`, `get_pod_events`,
   `get_pod_describe_summary`, `query_prometheus`) to gather real evidence
   from your actual cluster.
4. It cross-references the runbook guidance against what it actually
   observes, and answers with Root Cause / Evidence / Recommended Fix.

This is the same pattern real AIOps/LLMOps platforms use: retrieval for
institutional knowledge, live tool calls for ground truth, an LLM to
synthesize both.

---

## Step-by-step: finish and run the project

### Step 1 — Local environment (30 min)

```bash
cd k8s-ai-copilot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Get an OpenAI API key (or swap `ChatOpenAI`/`OpenAIEmbeddings` for a local
model via Ollama if you'd rather not pay — see "Free alternative" below)
and put it in `.env`.

### Step 2 — Spin up a local Kubernetes cluster (30–45 min)

Install `kind` (Kubernetes-in-Docker) — free, runs on your laptop:

```bash
brew install kind kubectl helm     # or the Linux/Windows equivalent
kind create cluster --name copilot-demo
kubectl cluster-info
```

Deploy a sample microservices app so you have something real to break:

```bash
kubectl create namespace demo
kubectl apply -n demo -f https://raw.githubusercontent.com/GoogleCloudPlatform/microservices-demo/main/release/kubernetes-manifests.yaml
kubectl get pods -n demo -w
```

Set `K8S_NAMESPACE=demo` in your `.env`.

### Step 3 — Install Prometheus (20 min)

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install kube-prom prometheus-community/kube-prometheus-stack -n monitoring --create-namespace
kubectl port-forward -n monitoring svc/kube-prom-kube-prometheus-prometheus 9090:9090
```

Leave that port-forward running in a separate terminal — it's what
`PROMETHEUS_URL=http://localhost:9090` in your `.env` points to.

### Step 4 — Test the MCP server standalone (15 min)

Before wiring it into the agent, confirm it actually talks to your cluster:

```bash
pip install "mcp[cli]"
mcp dev mcp_server/k8s_mcp_server.py
```

This opens the MCP Inspector in your browser. Try calling `list_pods` with
namespace `demo` — you should see your real pods come back. This step
alone is a legitimate resume/demo artifact even before the agent exists.

### Step 5 — Ingest the runbooks (5 min)

```bash
python rag/ingest.py
```

This embeds the 5 starter runbooks into a local Chroma store at
`./chroma_store`. Test retrieval directly:

```bash
python rag/query.py "pod keeps crashing with out of memory"
```

You should see the OOMKilled runbook come back as the top match.

**Extend this**: write 5–10 more runbooks based on real incidents you've
handled at Experian/Hitachi (genericized, no confidential details) — this
is what makes the project yours instead of a tutorial clone.

### Step 6 — Break something on purpose (15 min)

This is the fun part, and it's what you'll actually demo:

```bash
# Force an OOMKill
kubectl patch deployment cartservice -n demo -p \
  '{"spec":{"template":{"spec":{"containers":[{"name":"server","resources":{"limits":{"memory":"10Mi"}}}]}}}}'

# Watch it crash
kubectl get pods -n demo -w
```

### Step 7 — Run the agent end-to-end (10 min)

```bash
python agent/agent.py "why is cartservice crashlooping in the demo namespace?"
```

The agent should: retrieve the OOM runbook, call `get_pod_describe_summary`
and `get_pod_logs` on the actual crashing pod, and give you a diagnosis
that matches what you'd have found manually — but in seconds.

### Step 8 — Launch the demo UI (5 min)

```bash
streamlit run app/streamlit_app.py
```

Ask it questions through the chat interface. This is what you screen-record
for your portfolio/LinkedIn.

### Step 9 — Record a 2-minute demo and write it up (1–2 hrs)

- Screen-record: break a pod → ask the copilot → show the diagnosis →
  show it matched the runbook.
- Add an architecture diagram to the README (draw.io or excalidraw.com,
  export as PNG, embed it).
- Push to a public GitHub repo with a clear README (this one, edited to
  reflect what you actually built).
- Add the repo link to your resume under a new "Projects" section and to
  your LinkedIn featured section.

### Step 10 — (Optional but strong) Deploy it

Containerize the Streamlit app, deploy it into the same `kind` cluster
(or a free-tier EKS/GKE cluster) via a Helm chart, and front it with
Ingress. This adds "containerized and deployed an LLM-powered app on
Kubernetes" to your resume — closes the loop between your DevOps skills
and the AI layer.

---

## Free alternative (no OpenAI cost)

Swap in a local model via [Ollama](https://ollama.com):

```python
# in ingest.py, query.py, agent.py
from langchain_ollama import OllamaEmbeddings, ChatOllama
embeddings = OllamaEmbeddings(model="nomic-embed-text")
llm = ChatOllama(model="llama3.1")
```

`ollama pull nomic-embed-text && ollama pull llama3.1` first. Slightly
weaker reasoning than GPT-4o but completely free and fully local — also a
good talking point ("built both a cloud-API and a fully local/offline
variant").

## What to say about this in an interview

- "I built an MCP server that exposes live Kubernetes cluster state as
  tools any LLM client can call — pods, logs, events, and Prometheus
  alerts."
- "I paired it with a RAG pipeline over our runbooks so the agent grounds
  its diagnosis in institutional knowledge, not just live telemetry."
- "It's the same architecture pattern as AWS DevOps Guru or Datadog's
  AI features, but self-hosted and fully under my control."
