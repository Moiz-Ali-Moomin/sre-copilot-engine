# Node NotReady Runbook

## Overview
A Node enters `NotReady` state when the kubelet on that node stops reporting healthy status to the API server. This can cause pods on the node to be evicted and rescheduled.

## Symptoms
- `kubectl get nodes` shows one or more nodes as `NotReady`
- Pods on affected nodes become `Unknown` or `Terminating`
- New pods cannot be scheduled on the affected node
- Cluster autoscaler may provision new nodes

## Common Root Causes

### 1. Kubelet Crash or Hang
The kubelet process crashed, ran out of memory, or became unresponsive.

### 2. Node Resource Exhaustion
- Disk pressure (< 15% free space)
- Memory pressure (< 100Mi available)
- PID pressure (too many processes)

### 3. Network Issues
- Node lost network connectivity
- VPC/subnet issues
- CNI plugin failure

### 4. Kernel or OS Issues
- Kernel panic
- Kernel OOM killer targeting kubelet
- Corrupt filesystem
- Clock drift

### 5. Cloud Provider Issues
- Underlying VM failed
- Spot/preemptible instance terminated
- Availability zone outage

## Diagnostic Steps

### Step 1: Check Node Status
```bash
kubectl get nodes -o wide
kubectl describe node <node-name>
```
Look for Conditions: Ready, MemoryPressure, DiskPressure, PIDPressure.

### Step 2: Check Node Conditions
```bash
kubectl get node <node-name> -o jsonpath='{.status.conditions}' | jq .
```

### Step 3: SSH to Node (if accessible)
```bash
# Check kubelet
systemctl status kubelet
journalctl -u kubelet --since "10 minutes ago" -n 100

# Check resources
df -h
free -m
top -b -n 1 | head -20

# Check network
ping -c 3 <api-server-ip>
```

### Step 4: Check Cloud Provider
```bash
# AWS
aws ec2 describe-instance-status --instance-ids <id>

# GCP
gcloud compute instances describe <name> --zone <zone>

# Azure
az vm get-instance-view --name <name> --resource-group <rg>
```

### Step 5: Check Affected Pods
```bash
kubectl get pods --all-namespaces --field-selector spec.nodeName=<node-name>
```

## Remediation

### Immediate Actions
1. **Cordon the node** to prevent new scheduling:
```bash
kubectl cordon <node-name>
```

2. **Drain the node** (if pods need to be moved):
```bash
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data --timeout=120s
```

### For Kubelet Issues
1. SSH to node and restart kubelet:
```bash
systemctl restart kubelet
```
2. Check kubelet logs for crash reasons
3. Increase kubelet memory if OOM

### For Disk Pressure
1. Clean up unused images: `crictl rmi --prune`
2. Clean up old logs and temporary files
3. Increase node disk size

### For Network Issues
1. Check security groups / firewall rules
2. Restart CNI plugin (e.g., `kubectl delete pod -l k8s-app=calico-node -n kube-system`)
3. Check cloud provider VPC configuration

### For Cloud Provider Issues
1. Check cloud provider status pages
2. If spot/preemptible: these are expected; ensure cluster autoscaler is configured
3. For AZ outages: spread nodes across AZs using pod anti-affinity

## Escalation Criteria
- Severity: **HIGH** if multiple nodes affected or if critical workloads disrupted
- Severity: **CRITICAL** if >50% of nodes NotReady
- Contact: On-call SRE → Platform Engineering → Cloud Provider Support
