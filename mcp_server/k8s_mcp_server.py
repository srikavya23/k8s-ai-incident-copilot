"""
Kubernetes MCP Server
======================
Exposes live cluster state (pods, logs, events) and Prometheus alerts
as MCP tools that any MCP-compatible LLM client (Claude, LangChain agent,
etc.) can call directly.

Run standalone for testing:
    python k8s_mcp_server.py

Run as an MCP server (stdio transport, used by the LangChain agent):
    mcp dev k8s_mcp_server.py        # interactive inspector
    python k8s_mcp_server.py         # stdio mode (default __main__ below)
"""

import os
import requests
from datetime import datetime, timezone
from typing import Optional

from kubernetes import client, config
from kubernetes.client.rest import ApiException
from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

mcp = FastMCP("k8s-incident-copilot")

PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")
DEFAULT_NAMESPACE = os.environ.get("K8S_NAMESPACE", "default")


def _load_k8s_config():
    """Load kubeconfig locally, or in-cluster config if running inside a pod."""
    try:
        config.load_kube_config()
    except Exception:
        config.load_incluster_config()


_load_k8s_config()
core_v1 = client.CoreV1Api()


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def list_pods(namespace: str = DEFAULT_NAMESPACE) -> str:
    """List all pods in a namespace with their status and restart counts.

    Args:
        namespace: Kubernetes namespace to inspect. Defaults to the
            configured default namespace.
    """
    try:
        pods = core_v1.list_namespaced_pod(namespace=namespace)
    except ApiException as e:
        return f"Error listing pods: {e}"

    if not pods.items:
        return f"No pods found in namespace '{namespace}'."

    lines = []
    for pod in pods.items:
        restarts = sum(
            cs.restart_count for cs in (pod.status.container_statuses or [])
        )
        lines.append(
            f"{pod.metadata.name} | phase={pod.status.phase} | "
            f"restarts={restarts} | node={pod.spec.node_name}"
        )
    return "\n".join(lines)


@mcp.tool()
def get_pod_logs(
    pod_name: str,
    namespace: str = DEFAULT_NAMESPACE,
    tail_lines: int = 100,
    previous: bool = False,
) -> str:
    """Fetch recent logs for a specific pod.

    Args:
        pod_name: Exact name of the pod to fetch logs for.
        namespace: Kubernetes namespace the pod lives in.
        tail_lines: Number of most recent log lines to return.
        previous: If True, fetch logs from the previous (crashed)
            container instance instead of the current one. Use this
            when diagnosing CrashLoopBackOff.
    """
    try:
        logs = core_v1.read_namespaced_pod_log(
            name=pod_name,
            namespace=namespace,
            tail_lines=tail_lines,
            previous=previous,
        )
        return logs or "(no log output)"
    except ApiException as e:
        return f"Error fetching logs for {pod_name}: {e}"


@mcp.tool()
def get_pod_events(pod_name: str, namespace: str = DEFAULT_NAMESPACE) -> str:
    """Fetch recent Kubernetes events related to a specific pod
    (scheduling failures, image pull errors, OOM kills, probe failures).

    Args:
        pod_name: Exact name of the pod to fetch events for.
        namespace: Kubernetes namespace the pod lives in.
    """
    try:
        events = core_v1.list_namespaced_event(
            namespace=namespace,
            field_selector=f"involvedObject.name={pod_name}",
        )
    except ApiException as e:
        return f"Error fetching events for {pod_name}: {e}"

    if not events.items:
        return f"No events found for pod '{pod_name}'."

    lines = []
    for ev in sorted(events.items, key=lambda e: e.last_timestamp or datetime.min.replace(tzinfo=timezone.utc)):
        lines.append(f"[{ev.type}] {ev.reason}: {ev.message}")
    return "\n".join(lines)


@mcp.tool()
def get_pod_describe_summary(pod_name: str, namespace: str = DEFAULT_NAMESPACE) -> str:
    """Get a condensed 'kubectl describe pod' style summary: container
    states, restart reasons, and resource requests/limits.

    Args:
        pod_name: Exact name of the pod to describe.
        namespace: Kubernetes namespace the pod lives in.
    """
    try:
        pod = core_v1.read_namespaced_pod(name=pod_name, namespace=namespace)
    except ApiException as e:
        return f"Error describing {pod_name}: {e}"

    lines = [f"Pod: {pod.metadata.name}  Phase: {pod.status.phase}"]
    for cs in pod.status.container_statuses or []:
        state = cs.state
        if state.waiting:
            detail = f"waiting ({state.waiting.reason}: {state.waiting.message})"
        elif state.terminated:
            detail = (
                f"terminated ({state.terminated.reason}, "
                f"exit_code={state.terminated.exit_code})"
            )
        else:
            detail = "running"
        lines.append(f"  container={cs.name} restarts={cs.restart_count} state={detail}")

    for c in pod.spec.containers:
        req = (c.resources.requests or {}) if c.resources else {}
        lim = (c.resources.limits or {}) if c.resources else {}
        lines.append(f"  {c.name} requests={req} limits={lim}")

    return "\n".join(lines)


@mcp.tool()
def get_recent_alerts() -> str:
    """Fetch currently firing alerts from Prometheus Alertmanager-compatible
    /api/v1/alerts endpoint. Use this to see what's actively on fire
    cluster-wide before drilling into a specific pod.
    """
    try:
        resp = requests.get(f"{PROMETHEUS_URL}/api/v1/alerts", timeout=5)
        resp.raise_for_status()
        data = resp.json().get("data", {}).get("alerts", [])
    except Exception as e:
        return f"Error querying Prometheus alerts: {e}"

    if not data:
        return "No active alerts."

    lines = []
    for a in data:
        labels = a.get("labels", {})
        lines.append(
            f"[{a.get('state')}] {labels.get('alertname')} "
            f"pod={labels.get('pod', 'n/a')} severity={labels.get('severity', 'n/a')}"
        )
    return "\n".join(lines)


@mcp.tool()
def query_prometheus(promql: str) -> str:
    """Run an arbitrary PromQL instant query against Prometheus. Use this
    for metrics questions like CPU/memory usage or restart rates that
    aren't covered by the other tools.

    Args:
        promql: A valid PromQL expression, e.g.
            'rate(container_cpu_usage_seconds_total[5m])'
    """
    try:
        resp = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params={"query": promql},
            timeout=5,
        )
        resp.raise_for_status()
        result = resp.json().get("data", {}).get("result", [])
    except Exception as e:
        return f"Error querying Prometheus: {e}"

    if not result:
        return "Query returned no data."
    return "\n".join(str(r) for r in result[:20])


if __name__ == "__main__":
    # stdio transport — this is what the LangChain MCP adapter connects to.
    mcp.run(transport="stdio")
