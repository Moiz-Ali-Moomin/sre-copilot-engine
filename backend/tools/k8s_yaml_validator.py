"""
AI DevOps Incident Copilot — Kubernetes YAML Validator Tool.

Validates Kubernetes manifests against common misconfiguration
patterns and best-practice violations.
"""



from typing import Any, Dict, List

import yaml
from langchain_core.tools import tool


# ── Validation Rules ────────────────────────────────────────────────────

def _check_resource_limits(spec: Dict) -> List[Dict[str, str]]:
    """Check containers for missing resource requests/limits."""
    issues = []
    containers = spec.get("containers", [])
    init_containers = spec.get("initContainers", [])

    for container in containers + init_containers:
        name = container.get("name", "unnamed")
        resources = container.get("resources", {})

        if not resources:
            issues.append({
                "severity": "HIGH",
                "field": f"containers[{name}].resources",
                "message": f"Container '{name}' has no resource requests or limits defined. "
                           "This can lead to OOMKilled or resource contention.",
                "recommendation": "Add resources.requests and resources.limits for CPU and memory.",
            })
        else:
            if not resources.get("limits"):
                issues.append({
                    "severity": "MEDIUM",
                    "field": f"containers[{name}].resources.limits",
                    "message": f"Container '{name}' has no resource limits. Pod may consume unbounded resources.",
                    "recommendation": "Set memory and CPU limits.",
                })
            if not resources.get("requests"):
                issues.append({
                    "severity": "MEDIUM",
                    "field": f"containers[{name}].resources.requests",
                    "message": f"Container '{name}' has no resource requests. Scheduler may place pod incorrectly.",
                    "recommendation": "Set memory and CPU requests (usually 50-80% of limits).",
                })

    return issues


def _check_probes(spec: Dict) -> List[Dict[str, str]]:
    """Check for missing liveness/readiness probes."""
    issues = []
    for container in spec.get("containers", []):
        name = container.get("name", "unnamed")

        if not container.get("livenessProbe"):
            issues.append({
                "severity": "MEDIUM",
                "field": f"containers[{name}].livenessProbe",
                "message": f"Container '{name}' has no liveness probe. Kubelet cannot detect deadlocks.",
                "recommendation": "Add a livenessProbe (HTTP GET, TCP, or exec).",
            })

        if not container.get("readinessProbe"):
            issues.append({
                "severity": "MEDIUM",
                "field": f"containers[{name}].readinessProbe",
                "message": f"Container '{name}' has no readiness probe. Service may route traffic to unready pods.",
                "recommendation": "Add a readinessProbe to gate traffic routing.",
            })

    return issues


def _check_security_context(spec: Dict) -> List[Dict[str, str]]:
    """Check for security best practices."""
    issues = []
    for container in spec.get("containers", []):
        name = container.get("name", "unnamed")
        sc = container.get("securityContext", {})

        if sc.get("privileged", False):
            issues.append({
                "severity": "CRITICAL",
                "field": f"containers[{name}].securityContext.privileged",
                "message": f"Container '{name}' runs in privileged mode. This is a severe security risk.",
                "recommendation": "Remove privileged: true unless absolutely required.",
            })

        if not sc.get("runAsNonRoot") and not sc.get("runAsUser"):
            issues.append({
                "severity": "LOW",
                "field": f"containers[{name}].securityContext.runAsNonRoot",
                "message": f"Container '{name}' may run as root.",
                "recommendation": "Set runAsNonRoot: true or specify runAsUser.",
            })

        if sc.get("readOnlyRootFilesystem") is None:
            issues.append({
                "severity": "LOW",
                "field": f"containers[{name}].securityContext.readOnlyRootFilesystem",
                "message": f"Container '{name}' has writable root filesystem.",
                "recommendation": "Set readOnlyRootFilesystem: true for immutable containers.",
            })

    return issues


def _check_image_policy(spec: Dict) -> List[Dict[str, str]]:
    """Check image tags and pull policies."""
    issues = []
    for container in spec.get("containers", []):
        name = container.get("name", "unnamed")
        image = container.get("image", "")

        if image.endswith(":latest") or ":" not in image:
            issues.append({
                "severity": "MEDIUM",
                "field": f"containers[{name}].image",
                "message": f"Container '{name}' uses 'latest' tag or no tag: '{image}'. "
                           "This makes deployments non-reproducible.",
                "recommendation": "Pin to a specific image tag or sha256 digest.",
            })

        pull_policy = container.get("imagePullPolicy", "")
        if pull_policy == "Always" and ":" in image and not image.endswith(":latest"):
            issues.append({
                "severity": "LOW",
                "field": f"containers[{name}].imagePullPolicy",
                "message": f"Container '{name}' has imagePullPolicy: Always with a pinned tag. "
                           "This adds unnecessary latency.",
                "recommendation": "Use IfNotPresent for pinned tags.",
            })

    return issues


def _check_replicas(manifest: Dict) -> List[Dict[str, str]]:
    """Check replica count for availability."""
    issues = []
    kind = manifest.get("kind", "")
    spec = manifest.get("spec", {})

    if kind in ("Deployment", "StatefulSet"):
        replicas = spec.get("replicas")
        if replicas is not None and replicas < 2:
            issues.append({
                "severity": "MEDIUM",
                "field": "spec.replicas",
                "message": f"{kind} has {replicas} replica(s). Single-replica deployments "
                           "have no redundancy during rollouts or node failures.",
                "recommendation": "Use at least 2 replicas for production workloads.",
            })

    return issues


def _check_namespace(manifest: Dict) -> List[Dict[str, str]]:
    """Check namespace configuration."""
    issues = []
    metadata = manifest.get("metadata", {})
    namespace = metadata.get("namespace", "")

    if not namespace or namespace == "default":
        issues.append({
            "severity": "LOW",
            "field": "metadata.namespace",
            "message": "Resource is deployed to the 'default' namespace or no namespace specified.",
            "recommendation": "Deploy to a dedicated namespace for better isolation and RBAC.",
        })

    return issues


@tool
def validate_k8s_yaml(yaml_content: str) -> Dict[str, Any]:
    """
    Validate a Kubernetes YAML manifest against best practices
    and common misconfigurations.

    Checks for: missing resource limits, missing probes, security context
    issues, image tag policies, replica count, and namespace configuration.

    Use this tool when the user provides Kubernetes YAML files (Deployments,
    Services, StatefulSets, etc.) or when investigating K8s misconfigurations.

    Args:
        yaml_content: Raw YAML string of a Kubernetes manifest.

    Returns:
        Validation report with issues grouped by severity,
        plus a summary and pass/fail status.
    """
    # Parse YAML (handle multi-document)
    try:
        documents = list(yaml.safe_load_all(yaml_content))
    except yaml.YAMLError as exc:
        return {
            "valid_yaml": False,
            "parse_error": str(exc),
            "issues": [{
                "severity": "CRITICAL",
                "field": "yaml",
                "message": f"YAML parsing failed: {exc}",
                "recommendation": "Fix YAML syntax errors before proceeding.",
            }],
            "summary": f"YAML is malformed and cannot be parsed: {exc}",
        }

    all_issues: List[Dict[str, str]] = []

    for doc in documents:
        if not isinstance(doc, dict):
            continue

        kind = doc.get("kind", "Unknown")
        name = doc.get("metadata", {}).get("name", "unnamed")

        # Extract pod spec (handles Deployment, StatefulSet, DaemonSet, Job, Pod)
        pod_spec = None
        if kind == "Pod":
            pod_spec = doc.get("spec", {})
        elif kind in ("Deployment", "StatefulSet", "DaemonSet", "ReplicaSet"):
            pod_spec = doc.get("spec", {}).get("template", {}).get("spec", {})
        elif kind in ("Job", "CronJob"):
            job_spec = doc.get("spec", {})
            if kind == "CronJob":
                job_spec = job_spec.get("jobTemplate", {}).get("spec", {})
            pod_spec = job_spec.get("template", {}).get("spec", {})

        if pod_spec:
            all_issues.extend(_check_resource_limits(pod_spec))
            all_issues.extend(_check_probes(pod_spec))
            all_issues.extend(_check_security_context(pod_spec))
            all_issues.extend(_check_image_policy(pod_spec))

        all_issues.extend(_check_replicas(doc))
        all_issues.extend(_check_namespace(doc))

    # Group by severity
    severity_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for issue in all_issues:
        sev = issue.get("severity", "LOW")
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

    passed = severity_counts["CRITICAL"] == 0 and severity_counts["HIGH"] == 0

    return {
        "valid_yaml": True,
        "issues": all_issues,
        "severity_counts": severity_counts,
        "total_issues": len(all_issues),
        "passed": passed,
        "summary": (
            f"Validated YAML: {len(all_issues)} issues found. "
            f"Critical: {severity_counts['CRITICAL']}, High: {severity_counts['HIGH']}, "
            f"Medium: {severity_counts['MEDIUM']}, Low: {severity_counts['LOW']}. "
            f"{'PASSED' if passed else 'FAILED'} — "
            f"{'No critical/high issues.' if passed else 'Critical/high issues must be addressed.'}"
        ),
    }
