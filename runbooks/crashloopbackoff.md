# CrashLoopBackOff Runbook

## Overview
CrashLoopBackOff occurs when a container in a pod starts, crashes, and is restarted by Kubernetes repeatedly. The back-off timer doubles with each restart (10s, 20s, 40s, etc., up to 5 minutes).

## Symptoms
- Pod status shows `CrashLoopBackOff`
- Container restart count is increasing
- `kubectl describe pod` shows `Back-off restarting failed container`
- Application logs show errors before the container exits

## Common Root Causes

### 1. Application Error on Startup
The application crashes during initialization due to:
- Missing environment variables or configuration
- Database connection failures
- Invalid configuration files
- Missing dependencies or volumes

### 2. Insufficient Resources
- Container hits memory limit (OOMKilled → CrashLoopBackOff cycle)
- CPU throttling causes health check timeouts

### 3. Liveness Probe Misconfiguration
- Probe starts too early (before app is ready)
- Probe timeout too short
- Wrong endpoint or port

### 4. Image Issues
- Application binary not found in container
- Wrong entrypoint/command
- Missing shared libraries

## Diagnostic Steps

### Step 1: Check Pod Events
```bash
kubectl describe pod <pod-name> -n <namespace>
```
Look for: Last State, Exit Code, Events section.

### Step 2: Check Container Logs
```bash
kubectl logs <pod-name> -n <namespace> --previous
```
The `--previous` flag shows logs from the last crashed container.

### Step 3: Check Exit Code
- Exit Code 0: Application completed (not an error, but unexpected)
- Exit Code 1: Application error
- Exit Code 137: OOMKilled (SIGKILL)
- Exit Code 139: Segmentation fault
- Exit Code 143: SIGTERM (graceful shutdown timeout)

### Step 4: Check Resource Usage
```bash
kubectl top pod <pod-name> -n <namespace>
```

### Step 5: Check Environment Variables
```bash
kubectl exec <pod-name> -n <namespace> -- env
```

## Remediation

### For Application Errors
1. Fix the application code or configuration
2. Ensure all required environment variables are set
3. Verify database/service connectivity
4. Check volume mounts

### For Resource Issues
1. Increase memory limits: `resources.limits.memory`
2. Increase CPU limits: `resources.limits.cpu`
3. Set proper requests: typically 50-80% of limits

### For Probe Issues
1. Add `initialDelaySeconds` to liveness probe (30-60s)
2. Increase `timeoutSeconds` and `failureThreshold`
3. Verify probe endpoint responds correctly

### For Image Issues
1. Verify image tag exists and is pullable
2. Check entrypoint/command in Dockerfile
3. Test container locally: `docker run -it <image> /bin/sh`

## Escalation Criteria
- Severity: **HIGH** if affecting production traffic
- Escalate if: crash loop persists after 3 restart cycles with no clear root cause
- Contact: On-call SRE → Team Lead → Incident Commander
