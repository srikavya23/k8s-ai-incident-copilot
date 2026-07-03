# Runbook: mTLS Certificate Expiry (Service Mesh)

## Symptoms
- Sudden 503s between services within the mesh
- Istio proxy logs show certificate verify failed or expired certificate

## Root Cause
Istio's workload certificates (issued by istiod, default 24h TTL) failed
to rotate, usually because istiod was unreachable or under load, or a
custom Certificate Authority's root cert expired.

## Diagnosis Steps
1. Check istiod pod health and logs for certificate rotation errors.
2. Check the affected pod's Envoy sidecar cert expiry via istioctl.
3. Confirm the root CA cert (if using cert-manager) hasn't expired.

## Resolution
- Restart istiod if unhealthy, which triggers redistribution of certs.
- If root CA expired, rotate the CA per your cert-manager/Vault PKI
  process - this is a bigger, planned operation, not a quick fix.

## Prevention
- Alert on certificate expiry approaching (30/7/1 day thresholds).
