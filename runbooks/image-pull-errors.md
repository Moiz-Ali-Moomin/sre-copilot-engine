# ImagePullBackOff / ErrImagePull Runbook

## Overview
ImagePullBackOff occurs when Kubernetes cannot pull the container image from the registry. After initial failure (ErrImagePull), Kubernetes applies an exponential back-off for retries.

## Symptoms
- Pod status shows `ImagePullBackOff` or `ErrImagePull`
- Pod is stuck in `Pending` state
- Events show "Failed to pull image" messages

## Common Root Causes

### 1. Wrong Image Name or Tag
Image name is misspelled, tag doesn't exist, or tag was overwritten.

### 2. Authentication Failure
Missing or expired credentials for a private registry.

### 3. Registry Unavailable
The container registry is down, unreachable, or experiencing rate limits.

### 4. Network Issues
Cluster nodes cannot reach the registry due to firewall rules, proxy settings, or DNS issues.

### 5. Image Deleted
The image or tag was deleted from the registry.

## Diagnostic Steps

### Step 1: Check Pod Events
```bash
kubectl describe pod <pod-name> -n <namespace>
```
Look for the specific error message in Events.

### Step 2: Verify Image Exists
```bash
# For Docker Hub
docker manifest inspect <image>:<tag>

# For private registry
curl -u <user>:<pass> https://<registry>/v2/<repo>/tags/list
```

### Step 3: Check Image Pull Secrets
```bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.imagePullSecrets}'
kubectl get secret <secret-name> -n <namespace> -o jsonpath='{.data.\.dockerconfigjson}' | base64 -d
```

### Step 4: Test Registry Access from Node
```bash
kubectl run test --image=<image>:<tag> --restart=Never -- echo "success"
kubectl logs test
kubectl delete pod test
```

### Step 5: Check Network/DNS
```bash
kubectl run dns-test --image=busybox --restart=Never -- nslookup <registry-hostname>
```

## Remediation

### For Wrong Image Name/Tag
1. Verify the exact image name and tag in the registry
2. Update the deployment manifest with the correct image
3. Consider using image digest instead of tags for immutability

### For Authentication Issues
1. Create or update the image pull secret:
```bash
kubectl create secret docker-registry regcred \
  --docker-server=<registry> \
  --docker-username=<user> \
  --docker-password=<pass> \
  -n <namespace>
```
2. Ensure the secret is referenced in the pod spec:
```yaml
imagePullSecrets:
  - name: regcred
```
3. Check if the secret has expired and renew if needed

### For Registry Rate Limits
1. Set up a pull-through cache or mirror
2. Use `imagePullPolicy: IfNotPresent` for tagged images
3. Pre-pull images on nodes during maintenance windows

### For Network Issues
1. Check firewall rules allow outbound HTTPS (443) to registry
2. Configure HTTP proxy if required
3. Verify DNS resolution from nodes

## Escalation Criteria
- Severity: **MEDIUM** — prevents new deployments but existing pods are unaffected
- Severity becomes **HIGH** if affecting rollouts during an active incident
- Contact: Platform Engineering → Registry Admin
