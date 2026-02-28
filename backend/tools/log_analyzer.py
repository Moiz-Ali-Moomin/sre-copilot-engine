"""
AI DevOps Incident Copilot — Log Analyzer Tool.

Parses log content to extract error patterns, stack traces,
timestamps, pod names, and error frequencies.
"""



import re
from collections import Counter
from typing import Any, Dict, List

from langchain_core.tools import tool


def _extract_error_lines(log_content: str) -> List[str]:
    """Extract lines containing error indicators."""
    error_patterns = [
        r"(?i)\b(error|err|fatal|panic|exception|traceback|failed|failure|crash)\b",
        r"(?i)\b(oom|killed|timeout|refused|denied|unauthorized)\b",
        r"(?i)\b(CrashLoopBackOff|ImagePullBackOff|ErrImagePull|OOMKilled)\b",
        r"(?i)\b(BackOff|restarting|evicted|unhealthy|NotReady)\b",
    ]
    combined = "|".join(error_patterns)
    lines = log_content.split("\n")
    return [line.strip() for line in lines if re.search(combined, line) and line.strip()]


def _extract_timestamps(log_content: str) -> List[str]:
    """Extract timestamps from log lines."""
    ts_patterns = [
        r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}",
        r"\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}",
    ]
    timestamps = []
    for pattern in ts_patterns:
        timestamps.extend(re.findall(pattern, log_content))
    return timestamps[:20]  # Cap at 20


def _extract_pod_names(log_content: str) -> List[str]:
    """Extract Kubernetes pod names from log content."""
    pod_pattern = r"[a-z][\w-]*-[a-f0-9]{5,10}-[a-z0-9]{5}"
    pods = list(set(re.findall(pod_pattern, log_content)))
    return pods[:20]


def _extract_error_codes(log_content: str) -> List[str]:
    """Extract HTTP status codes and exit codes."""
    http_codes = re.findall(r"\b[45]\d{2}\b", log_content)
    exit_codes = re.findall(r"exit\s*(?:code|status)[:\s]*(\d+)", log_content, re.IGNORECASE)
    return list(set(http_codes + exit_codes))[:20]


def _extract_stack_traces(log_content: str) -> List[str]:
    """Extract stack trace blocks."""
    traces = []
    trace_starts = [
        r"Traceback \(most recent call last\)",
        r"Exception in thread",
        r"panic:",
        r"goroutine \d+",
        r"at [\w./]+:\d+",
    ]
    lines = log_content.split("\n")
    in_trace = False
    current_trace: List[str] = []

    for line in lines:
        if any(re.search(pat, line) for pat in trace_starts):
            in_trace = True
            current_trace = [line]
        elif in_trace:
            if line.strip() and (line.startswith(" ") or line.startswith("\t") or re.match(r"\s+at\s", line)):
                current_trace.append(line)
            else:
                if current_trace:
                    traces.append("\n".join(current_trace))
                in_trace = False
                current_trace = []

    if current_trace:
        traces.append("\n".join(current_trace))

    return traces[:5]


def _compute_error_frequency(error_lines: List[str]) -> Dict[str, int]:
    """Count frequency of error keywords."""
    keywords = [
        "error", "fatal", "panic", "exception", "timeout",
        "oom", "crash", "failed", "refused", "denied",
        "CrashLoopBackOff", "OOMKilled", "ImagePullBackOff",
    ]
    counter: Counter = Counter()
    for line in error_lines:
        for kw in keywords:
            if kw.lower() in line.lower():
                counter[kw] += 1
    return dict(counter.most_common(10))


@tool
def analyze_logs(log_content: str) -> Dict[str, Any]:
    """
    Analyze log content to identify error patterns, extract timestamps,
    pod names, stack traces, and compute error frequency.

    Use this tool when the user provides log output from Kubernetes pods,
    system logs, application logs, or kubectl describe output.

    Args:
        log_content: Raw log text to analyze.

    Returns:
        Structured analysis with error lines, patterns, timestamps,
        pod names, stack traces, and error frequency counts.
    """
    error_lines = _extract_error_lines(log_content)
    timestamps = _extract_timestamps(log_content)
    pod_names = _extract_pod_names(log_content)
    error_codes = _extract_error_codes(log_content)
    stack_traces = _extract_stack_traces(log_content)
    error_frequency = _compute_error_frequency(error_lines)

    total_lines = len(log_content.split("\n"))
    error_ratio = len(error_lines) / max(total_lines, 1)

    return {
        "total_lines": total_lines,
        "error_lines_count": len(error_lines),
        "error_ratio": round(error_ratio, 4),
        "error_lines": error_lines[:30],  # Top 30
        "timestamps": timestamps,
        "pod_names": pod_names,
        "error_codes": error_codes,
        "stack_traces": stack_traces,
        "error_frequency": error_frequency,
        "summary": (
            f"Analyzed {total_lines} log lines. "
            f"Found {len(error_lines)} error lines ({error_ratio:.1%} error ratio). "
            f"Detected {len(pod_names)} unique pods, {len(stack_traces)} stack traces. "
            f"Top error patterns: {', '.join(f'{k}({v})' for k, v in list(error_frequency.items())[:5])}"
        ),
    }
