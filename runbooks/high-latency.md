# High Latency / Slow API Responses Runbook

## Overview
High latency manifests as increased response times for API endpoints, typically measured as p50/p95/p99 latency. This runbook covers diagnosing and remediating latency spikes in Kubernetes-hosted services.

## Symptoms
- API response times exceed SLO thresholds
- Users report slow loading or timeouts
- Monitoring alerts fire for latency SLI breach
- Upstream services report timeouts calling the affected service
- HTTP 504 (Gateway Timeout) errors increasing

## Common Root Causes

### 1. Resource Saturation
- CPU throttling due to low CPU limits
- Memory pressure causing GC pauses
- Pod at or near resource limits

### 2. Database / Downstream Issues
- Slow database queries (missing indexes, lock contention)
- Downstream service latency propagation
- Connection pool exhaustion
- Network latency to external services

### 3. Traffic Spike
- Traffic exceeds capacity (horizontal scaling insufficient)
- Bot traffic or DDoS
- Retry storms from upstream services

### 4. Application Issues
- N+1 query problems
- Synchronous blocking calls
- Missing caching
- Large payload serialization
- Thread pool exhaustion

### 5. Infrastructure Issues
- Network congestion between AZs
- Node resource contention (noisy neighbors)
- Kubernetes DNS resolution delays
- Service mesh (Istio/Linkerd) overhead

## Diagnostic Steps

### Step 1: Quantify the Problem
```bash
# Check current pod resource usage
kubectl top pods -n <namespace> --sort-by=cpu
kubectl top pods -n <namespace> --sort-by=memory
```

### Step 2: Check Pod Health
```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
```
Look for: restarts, throttling, pending pods, unready endpoints.

### Step 3: Check Resource Limits
```bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.containers[*].resources}'
```
Compare usage (from `kubectl top`) vs limits.

### Step 4: Check Application Metrics
- Request rate, error rate, latency (RED metrics)
- Database connection pool utilization
- Thread/goroutine count
- GC pause frequency and duration

### Step 5: Check Dependencies
```bash
# Test DNS resolution time
kubectl exec <pod> -n <namespace> -- time nslookup <service>

# Test downstream latency
kubectl exec <pod> -n <namespace> -- curl -o /dev/null -s -w '%{time_total}' http://<downstream-service>/health
```

### Step 6: Check HPA
```bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>
```

## Remediation

### Immediate (< 5 min)
1. **Scale up** if at capacity:
```bash
kubectl scale deployment <name> -n <namespace> --replicas=<new-count>
```
2. **Restart pods** if suspected memory leak or stuck threads:
```bash
kubectl rollout restart deployment <name> -n <namespace>
```

### Short-term (< 1 hour)
1. **Increase resource limits** if CPU throttled:
```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1000m"
    memory: "1Gi"
```
2. **Add read replicas** for database if queries are slow
3. **Enable caching** (Redis/Memcached) for hot paths
4. **Tune HPA** for faster scaling:
```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 30
    policies:
      - type: Percent
        value: 100
        periodSeconds: 30
```

### Long-term
1. Optimize slow queries (add indexes, query analysis)
2. Implement circuit breakers for downstream calls
3. Add request-level timeouts and retries with backoff
4. Profile and optimize application code
5. Consider CDN for cacheable responses
6. Implement graceful degradation

## Escalation Criteria
- Severity: **MEDIUM** if latency is 2-5x normal
- Severity: **HIGH** if latency is >5x normal or causing SLO breach
- Severity: **CRITICAL** if causing cascading failures or complete unavailability
- Contact: Application Team → SRE → Platform Engineering
