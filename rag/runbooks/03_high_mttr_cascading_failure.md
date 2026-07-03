# Runbook: Cascading Failure / High MTTR Incident

## Symptoms
- Multiple services alerting simultaneously
- Error rates spike across dependent services, not just the origin service
- On-call takes longer than usual to identify root cause (drives up MTTR)

## Root Cause
Typically a single upstream service degrades (latency or errors) and
downstream services without circuit breakers or timeouts cascade into
failure as they pile up retries and exhaust connection pools.

## Diagnosis Steps
1. Use distributed tracing (OpenTelemetry/Jaeger) to find the first
   service in the request chain that shows elevated latency or errors.
2. Check Istio/service mesh metrics for retry storms.
3. Correlate the timeline: which service alerted first?

## Resolution
- Apply or tighten circuit breaker settings (Istio DestinationRule
  outlier detection) on the failing upstream.
- Manually scale or restart the degraded service if it's a resource issue.

## Prevention
- Circuit breakers and sane timeouts on every service-to-service call.
- Dashboards that show the dependency graph so root cause is visible
  in seconds, not minutes.
