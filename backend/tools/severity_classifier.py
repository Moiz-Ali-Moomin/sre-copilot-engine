"""
AI DevOps Incident Copilot — Severity Classifier Tool.

Classifies incident severity using keyword-based heuristics
enhanced with contextual scoring.
"""



from typing import Any, Dict, List, Tuple

from langchain_core.tools import tool

# ── Keyword-to-Severity Mapping ────────────────────────────────────────

SEVERITY_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    "Critical": [
        ("data loss", 0.95),
        ("data corruption", 0.95),
        ("security breach", 0.95),
        ("cluster down", 0.95),
        ("all nodes", 0.90),
        ("production outage", 0.95),
        ("total failure", 0.90),
        ("cascading failure", 0.90),
        ("dns failure", 0.85),
        ("etcd", 0.85),
        ("control plane", 0.85),
        ("api server down", 0.90),
        ("certificate expired", 0.85),
    ],
    "High": [
        ("OOMKilled", 0.85),
        ("CrashLoopBackOff", 0.80),
        ("node NotReady", 0.80),
        ("pod evict", 0.80),
        ("persistent volume", 0.75),
        ("database connection", 0.75),
        ("memory pressure", 0.80),
        ("disk pressure", 0.80),
        ("pid pressure", 0.75),
        ("service unavailable", 0.80),
        ("502", 0.75),
        ("503", 0.80),
        ("connection refused", 0.75),
        ("panic", 0.80),
        ("fatal", 0.80),
        ("segfault", 0.85),
    ],
    "Medium": [
        ("ImagePullBackOff", 0.70),
        ("ErrImagePull", 0.70),
        ("CreateContainerConfigError", 0.65),
        ("high latency", 0.65),
        ("timeout", 0.65),
        ("429", 0.60),
        ("rate limit", 0.60),
        ("certificate expir", 0.70),
        ("deprecated", 0.55),
        ("warning", 0.50),
        ("restart", 0.55),
        ("backoff", 0.60),
        ("health check fail", 0.65),
        ("readiness probe fail", 0.65),
        ("liveness probe fail", 0.70),
    ],
    "Low": [
        ("pending", 0.40),
        ("pulling image", 0.35),
        ("scaling", 0.30),
        ("scheduled", 0.25),
        ("info", 0.20),
        ("notice", 0.25),
        ("configuration", 0.35),
        ("slow", 0.40),
        ("minor", 0.30),
    ],
}


def _classify_severity(text: str) -> Tuple[str, float, List[Dict[str, Any]]]:
    """
    Classify severity based on keyword matching with confidence scoring.

    Returns (severity, confidence, matched_keywords).
    """
    text_lower = text.lower()
    matches: List[Dict[str, Any]] = []

    for severity, keywords in SEVERITY_KEYWORDS.items():
        for keyword, base_confidence in keywords:
            if keyword.lower() in text_lower:
                # Count occurrences for confidence boost
                count = text_lower.count(keyword.lower())
                boosted = min(base_confidence + (count - 1) * 0.02, 0.99)
                matches.append({
                    "keyword": keyword,
                    "severity": severity,
                    "confidence": round(boosted, 3),
                    "occurrences": count,
                })

    if not matches:
        return "Medium", 0.3, []

    # Sort by severity rank then confidence
    severity_rank = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
    matches.sort(key=lambda m: (severity_rank.get(m["severity"], 0), m["confidence"]), reverse=True)

    top_match = matches[0]
    # Confidence is boosted if multiple high-severity keywords match
    high_severity_matches = [m for m in matches if severity_rank.get(m["severity"], 0) >= 3]
    if len(high_severity_matches) > 2:
        final_confidence = min(top_match["confidence"] + 0.05, 0.99)
    else:
        final_confidence = top_match["confidence"]

    return top_match["severity"], round(final_confidence, 3), matches[:10]


@tool
def classify_severity(incident_text: str) -> Dict[str, Any]:
    """
    Classify the severity of an incident based on keywords and context.

    Uses a curated keyword-to-severity mapping with confidence scoring.
    Severity levels: Low, Medium, High, Critical.

    Use this tool to determine the urgency and impact level of an incident
    based on log content, error messages, or incident descriptions.

    Args:
        incident_text: Text content describing the incident (logs, errors, description).

    Returns:
        Severity classification with confidence score, matched keywords,
        and reasoning.
    """
    severity, confidence, matched_keywords = _classify_severity(incident_text)

    # Generate explanation
    if matched_keywords:
        top_keywords = [m["keyword"] for m in matched_keywords[:5]]
        explanation = (
            f"Classified as {severity} severity (confidence: {confidence:.0%}) "
            f"based on detected keywords: {', '.join(top_keywords)}."
        )
    else:
        explanation = (
            "No strong severity indicators detected. Defaulting to Medium severity "
            "with low confidence. Manual review recommended."
        )

    return {
        "severity": severity,
        "confidence_score": confidence,
        "matched_keywords": matched_keywords,
        "explanation": explanation,
        "recommendation": {
            "Critical": "Immediate response required. Engage on-call and incident commander.",
            "High": "Urgent attention needed. Begin investigation and prepare for escalation.",
            "Medium": "Schedule investigation. Monitor for degradation.",
            "Low": "Track and address during normal operations.",
        }.get(severity, "Review and assess."),
    }
