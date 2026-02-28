# OOMKilled Runbook

## Overview
OOMKilled (Out of Memory Killed) occurs when a container exceeds its memory limit and is terminated by the Linux kernel's OOM killer. The container is killed with SIGKILL (exit code 137).

## Symptoms
- Pod status shows `OOMKilled` in last termination reason
- Exit code 137 in pod events
- Container restarts frequently
- `dmesg` on the node shows OOM killer messages

## Common Root Causes

### 1. Memory Limit Too Low
The container's memory limit is set below what the application actually needs during normal operation.

### 2. Memory Leak
The application has a memory leak causing gradual memory increase until the limit is hit.

### 3. Spike in Traffic
Sudden increase in requests causes memory usage to spike beyond the limit.

### 4. Large Payload Processing
Processing large files, images, or data sets that exceed available memory.

### 5. JVM / Runtime Configuration
For Java: Heap size exceeds container memory limit.
For Node.js: Default V8 heap limit mismatches container resources.

## Diagnostic Steps

### Step 1: Confirm OOMKilled
```bash
kubectl describe pod <pod-name> -n <namespace>
```
Look for:
```
Last State: Terminated
Reason: OOMKilled
Exit Code: 137
```

### Step 2: Check Current Memory Settings
```bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.containers[*].resources}'
```

### Step 3: Check Historical Memory Usage
```bash
kubectl top pod <pod-name> -n <namespace> --containers
```

### Step 4: Check Node Memory
```bash
kubectl top node
kubectl describe node <node-name> | grep -A 5 "Allocated resources"
```

### Step 5: Profile Application Memory
- For Java: Enable `-XX:NativeMemoryTracking=summary`
- For Node.js: Use `--max-old-space-size` and heap snapshots
- For Python: Use `tracemalloc` or `memory_profiler`
- For Go: Use `pprof` with `/debug/pprof/heap`

## Remediation

### Immediate
1. Increase memory limit to 1.5-2x current value
2. Roll out the updated deployment
3. Monitor memory usage over several minutes

### For Memory Leaks
1. Profile the application to find the leak source
2. Fix the leak in application code
3. As a temporary measure, set up periodic restarts

### For JVM Applications
```yaml
resources:
  limits:
    memory: "1Gi"
env:
  - name: JAVA_OPTS
    value: "-Xmx768m -Xms512m"  # Keep heap < container limit
```
Rule: JVM heap should be ~75% of the container memory limit.

### For Node.js Applications
```yaml
env:
  - name: NODE_OPTIONS
    value: "--max-old-space-size=768"  # ~75% of memory limit
```

### Resource Recommendations
- Set requests = 50-80% of limits
- Memory limit should accommodate peak usage + 20% headroom
- Use VPA (Vertical Pod Autoscaler) for automatic right-sizing

## Escalation Criteria
- Severity: **HIGH** — OOMKilled usually means service disruption
- Escalate if: pods are cycling OOM kills faster than every 5 minutes
- Escalate if: the issue affects multiple pods simultaneously
- Contact: On-call SRE → Application Team → Platform Engineering
