# Runbook: Pod Stuck Pending - Insufficient Resources

## Symptoms
- Pod status remains Pending indefinitely
- Events show "0/N nodes are available: insufficient cpu/memory"

## Root Cause
The cluster's nodes don't have enough allocatable CPU/memory to satisfy
the pod's resource requests, or node affinity/taints are excluding all
available nodes.

## Diagnosis Steps
1. Check pod events for the exact scheduling failure reason.
2. Check node allocatable resources vs current usage via kubectl describe
   nodes or Prometheus.
3. Check if node affinity, taints, or topology spread constraints are
   too restrictive.

## Resolution
- Scale the node group (Cluster Autoscaler should normally handle this).
- Reduce the pod's resource requests if they were set too high.
- Relax affinity/taint rules if unnecessarily restrictive.

## Prevention
- Enable Cluster Autoscaler or Karpenter with appropriate node group limits.
- Alert when allocatable headroom on any node pool drops below 20%.
