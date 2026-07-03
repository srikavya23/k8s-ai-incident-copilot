# Runbook: CrashLoopBackOff due to OOMKilled

## Symptoms
- Pod status shows CrashLoopBackOff
- kubectl describe pod shows container state "terminated" with reason OOMKilled
- Restart count increasing steadily

## Root Cause
The container exceeded its memory limit and the kubelet killed it. Common
causes: memory limit set too low for the workload, a memory leak in the
application, or a traffic spike causing higher memory usage than baseline.

## Diagnosis Steps
1. Check container state: look for reason OOMKilled in the terminated state.
2. Compare memory limit to actual usage via Prometheus:
   container_memory_working_set_bytes{pod="<pod-name>"}
3. Check previous container logs (previous=true) for signs of a leak
   (steadily growing heap, no GC activity, large in-memory caches).

## Resolution
- Short term: increase the memory limit in the deployment manifest and
  redeploy via GitOps (commit + let ArgoCD sync).
- Long term: profile the application for memory leaks; add a
  VerticalPodAutoscaler in recommendation mode to right-size requests/limits.

## Prevention
- Set resource requests/limits based on observed p95 usage, not guesses.
- Add a Prometheus alert on container_memory_working_set_bytes approaching
  the limit, before OOMKill occurs.
