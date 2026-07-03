# Runbook: ImagePullBackOff

## Symptoms
- Pod stuck in Pending or ImagePullBackOff
- Events show "Failed to pull image" or "manifest unknown"

## Root Cause
Most commonly: a typo in the image tag, the image doesn't exist in the
registry, or the pod's service account lacks imagePullSecrets for a
private registry.

## Diagnosis Steps
1. Check pod events for the exact error message (typo vs auth vs missing tag).
2. Verify the image exists: docker pull <image>:<tag> locally or check
   the registry UI.
3. If private registry: confirm imagePullSecrets is set on the pod spec
   or the service account, and the secret hasn't expired.

## Resolution
- Fix the image tag/typo in the manifest, commit, let GitOps redeploy.
- If auth issue: recreate the registry secret and reference it correctly.

## Prevention
- Use image digest pinning or a CI step that verifies the image exists
  before the deployment manifest is merged.
- Alert on ImagePullBackOff events via a Kubernetes event exporter.
