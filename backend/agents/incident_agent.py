"""
AI DevOps Incident Copilot — LangGraph Agent Orchestration.

Defines the multi-tool agent pipeline using LangChain and OpenAI.
Supports both synchronous execution and SSE streaming.
"""



import asyncio
import json
import logging
from typing import AsyncGenerator, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import RateLimitError, APITimeoutError, APIStatusError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
)

from agents.prompts import SYSTEM_PROMPT, CONTEXT_TEMPLATE, FILE_CONTEXT_TEMPLATE
from config.settings import get_settings
from models.schemas import IncidentAnalysis, SeverityLevel, StreamChunk
from tools import (
    analyze_logs,
    classify_severity,
    retrieve_runbooks,
    synthesize_root_cause,
    validate_k8s_yaml,
)

logger = logging.getLogger("copilot.agents.incident_agent")

LLM_TIMEOUT_SECONDS = 120
LLM_MAX_RETRIES = 2
MAX_TOOL_ITERATIONS = 6

# All available tools
ALL_TOOLS = [
    analyze_logs,
    validate_k8s_yaml,
    retrieve_runbooks,
    classify_severity,
    synthesize_root_cause,
]

# P8: Singleton LLM client — reused across all requests to avoid per-request instantiation
_llm_instance: Optional[ChatOpenAI] = None


def _get_llm() -> ChatOpenAI:
    """Get or create the singleton LLM instance."""
    global _llm_instance
    if _llm_instance is None:
        settings = get_settings()
        _llm_instance = ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=0.1,
            streaming=True,
            model_kwargs={"response_format": {"type": "json_object"}},  # P7
        )
        logger.info("LLM client initialized (model=%s)", settings.openai_model)
    return _llm_instance


# P5: Retry predicate — only retry on rate limit, server errors, and timeouts
def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (RateLimitError, APITimeoutError, asyncio.TimeoutError, TimeoutError)):
        return True
    if isinstance(exc, APIStatusError) and exc.status_code >= 500:
        return True
    return False


@retry(
    stop=stop_after_attempt(LLM_MAX_RETRIES + 1),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    retry=retry_if_exception(_is_retryable),
    reraise=True,
)
async def _invoke_llm_with_timeout(llm, messages, timeout=LLM_TIMEOUT_SECONDS):
    """P5+P2: Invoke LLM with timeout and tenacity retry on transient errors."""
    return await asyncio.wait_for(llm.ainvoke(messages), timeout=timeout)



def _build_context(message: str, file_content: Optional[str], file_name: Optional[str]) -> str:
    """Build the user context string from message and optional file."""
    file_ctx = ""
    if file_content and file_name:
        file_ctx = FILE_CONTEXT_TEMPLATE.format(filename=file_name, content=file_content)
    elif file_content:
        file_ctx = FILE_CONTEXT_TEMPLATE.format(filename="uploaded_file", content=file_content)

    return CONTEXT_TEMPLATE.format(message=message, file_context=file_ctx)


def _parse_analysis(content: str) -> Optional[IncidentAnalysis]:
    """Parse the LLM's final JSON output into an IncidentAnalysis. Returns None on failure."""
    text = content.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:])
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                data = json.loads(text[start:end])
            except json.JSONDecodeError:
                logger.warning("Failed to parse LLM output as JSON")
                return None
        else:
            return None

    # P7: Validate required fields
    if "root_cause" not in data or "severity" not in data:
        logger.warning("LLM JSON missing required fields")
        return None

    severity_str = data.get("severity", "Medium")
    severity_map = {
        "low": SeverityLevel.LOW,
        "medium": SeverityLevel.MEDIUM,
        "high": SeverityLevel.HIGH,
        "critical": SeverityLevel.CRITICAL,
    }
    severity = severity_map.get(severity_str.lower(), SeverityLevel.MEDIUM)

    return IncidentAnalysis(
        root_cause=data.get("root_cause", "Unknown"),
        severity=severity,
        confidence_score=min(max(float(data.get("confidence_score", 0.5)), 0.0), 1.0),
        explanation=data.get("explanation", ""),
        remediation_steps=data.get("remediation_steps", []),
        suggested_slack_message=data.get("suggested_slack_message", ""),
    )


def _fallback_analysis(raw_text: str) -> IncidentAnalysis:
    """Return a safe fallback when JSON parsing completely fails."""
    return IncidentAnalysis(
        root_cause="Unable to parse structured output from LLM",
        severity=SeverityLevel.MEDIUM,
        confidence_score=0.3,
        explanation=raw_text,
        remediation_steps=["Review the raw output for actionable information"],
        suggested_slack_message="🔍 Incident analysis completed but requires manual review.",
    )


REPAIR_PROMPT = """Your previous response was not valid JSON or was missing required fields.
Please respond ONLY with a valid JSON object containing these exact fields:
{
    "root_cause": "string",
    "severity": "Low|Medium|High|Critical",
    "confidence_score": 0.0-1.0,
    "explanation": "string",
    "remediation_steps": ["step1", "step2"],
    "suggested_slack_message": "string"
}
Return ONLY the JSON, no other text."""


async def run_incident_agent(
    message: str,
    session_id: str,
    file_content: Optional[str] = None,
    file_name: Optional[str] = None,
) -> IncidentAnalysis:
    """
    Run the incident agent pipeline synchronously.

    Flow: tool selection → tool execution → context aggregation → LLM reasoning → structured output.
    """
    llm = _get_llm()
    llm_with_tools = llm.bind_tools(ALL_TOOLS)

    context = _build_context(message, file_content, file_name)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=context),
    ]

    # Step 1: Let LLM decide which tools to call
    response = await _invoke_llm_with_timeout(llm_with_tools, messages)
    messages.append(response)

    # Step 2: Execute tools if any were called
    from langchain_core.messages import ToolMessage

    tool_map = {t.name: t for t in ALL_TOOLS}
    iteration = 0
    last_tool_name = None
    consecutive_repeats = 0

    while response.tool_calls and iteration < MAX_TOOL_ITERATIONS:
        iteration += 1
        for tool_call in response.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            # C3: Detect consecutive duplicate tool calls
            if tool_name == last_tool_name:
                consecutive_repeats += 1
                if consecutive_repeats >= 2:
                    logger.warning("Tool %s called consecutively %d times — breaking loop", tool_name, consecutive_repeats + 1)
                    return IncidentAnalysis(
                        root_cause="Agent loop detected — repeated tool calls",
                        severity=SeverityLevel.MEDIUM,
                        confidence_score=0.2,
                        explanation=f"The agent called '{tool_name}' {consecutive_repeats + 1} times consecutively. Analysis aborted to prevent infinite loop.",
                        remediation_steps=["Retry with a more specific incident description", "Provide additional context or log files"],
                        suggested_slack_message="🔍 Incident analysis encountered a processing loop. Manual review required.",
                    )
            else:
                consecutive_repeats = 0
            last_tool_name = tool_name

            logger.info("Executing tool: %s (iteration %d/%d)", tool_name, iteration, MAX_TOOL_ITERATIONS)
            if tool_name in tool_map:
                try:
                    result = await tool_map[tool_name].ainvoke(tool_args)
                    tool_result = str(result)
                except Exception as exc:
                    logger.error("Tool %s failed: %s", tool_name, exc)
                    tool_result = f"Tool execution failed: {str(exc)}"
            else:
                tool_result = f"Unknown tool: {tool_name}"

            messages.append(ToolMessage(content=tool_result, tool_call_id=tool_call["id"]))

        # C2: LLM call with timeout + retry
        response = await _invoke_llm_with_timeout(llm_with_tools, messages)
        messages.append(response)

    if iteration >= MAX_TOOL_ITERATIONS:
        logger.warning("Max tool iterations (%d) reached", MAX_TOOL_ITERATIONS)

    # Step 3: Parse the final response (P7: with repair retry)
    analysis = _parse_analysis(response.content)
    if analysis is None:
        logger.warning("P7: First parse failed, attempting repair prompt")
        from langchain_core.messages import HumanMessage as HM
        messages.append(HM(content=REPAIR_PROMPT))
        repair_response = await _invoke_llm_with_timeout(llm_with_tools, messages)
        analysis = _parse_analysis(repair_response.content)
        if analysis is None:
            logger.error("P7: Repair retry also failed, returning fallback")
            analysis = _fallback_analysis(response.content)
    return analysis


async def run_incident_agent_stream(
    message: str,
    session_id: str,
    file_content: Optional[str] = None,
    file_name: Optional[str] = None,
) -> AsyncGenerator[StreamChunk, None]:
    """
    Run the incident agent with streaming output via SSE.

    Yields StreamChunk objects for each stage of the pipeline.
    """
    llm = _get_llm()
    llm_with_tools = llm.bind_tools(ALL_TOOLS)

    context = _build_context(message, file_content, file_name)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=context),
    ]

    yield StreamChunk(type="token", content="🔍 Analyzing incident...\n\n")

    # Step 1: Tool selection (C2: with timeout + retry)
    response = await _invoke_llm_with_timeout(llm_with_tools, messages)
    messages.append(response)

    # Step 2: Execute tools
    from langchain_core.messages import ToolMessage

    tool_map = {t.name: t for t in ALL_TOOLS}
    iteration = 0
    last_tool_name = None
    consecutive_repeats = 0

    while response.tool_calls and iteration < MAX_TOOL_ITERATIONS:
        iteration += 1
        for tool_call in response.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            # C3: Detect consecutive duplicate tool calls
            if tool_name == last_tool_name:
                consecutive_repeats += 1
                if consecutive_repeats >= 2:
                    logger.warning("Streaming: tool %s repeated %d times — breaking", tool_name, consecutive_repeats + 1)
                    yield StreamChunk(type="error", content=f"Agent loop detected: '{tool_name}' called repeatedly. Analysis aborted.")
                    return
            else:
                consecutive_repeats = 0
            last_tool_name = tool_name

            friendly_names = {
                "analyze_logs": "📋 Log Analyzer",
                "validate_k8s_yaml": "🔧 K8s YAML Validator",
                "retrieve_runbooks": "📖 Runbook Retriever",
                "classify_severity": "🚦 Severity Classifier",
                "synthesize_root_cause": "🧠 Root Cause Synthesizer",
            }
            display_name = friendly_names.get(tool_name, tool_name)

            yield StreamChunk(type="tool_start", content=f"Running {display_name}...", tool_name=tool_name)

            if tool_name in tool_map:
                try:
                    result = await tool_map[tool_name].ainvoke(tool_args)
                    tool_result = str(result)
                    yield StreamChunk(type="tool_end", content=f"✅ {display_name} complete", tool_name=tool_name)
                except Exception as exc:
                    logger.error("Tool %s failed: %s", tool_name, exc)
                    tool_result = f"Tool execution failed: {str(exc)}"
                    yield StreamChunk(type="tool_end", content=f"❌ {display_name} failed: {str(exc)}", tool_name=tool_name)
            else:
                tool_result = f"Unknown tool: {tool_name}"
                yield StreamChunk(type="tool_end", content=f"⚠️ Unknown tool: {tool_name}", tool_name=tool_name)

            messages.append(ToolMessage(content=tool_result, tool_call_id=tool_call["id"]))

        # C2: LLM call with timeout + retry
        response = await _invoke_llm_with_timeout(llm_with_tools, messages)
        messages.append(response)

    if iteration >= MAX_TOOL_ITERATIONS:
        logger.warning("Streaming: max tool iterations (%d) reached", MAX_TOOL_ITERATIONS)

    # Step 3: Stream the final response (P7: with repair retry)
    yield StreamChunk(type="token", content="\n\n🧠 Synthesizing final analysis...\n\n")

    try:
        analysis = _parse_analysis(response.content)
        if analysis is None:
            logger.warning("P7 stream: first parse failed, attempting repair")
            from langchain_core.messages import HumanMessage as HM
            messages.append(HM(content=REPAIR_PROMPT))
            repair_response = await _invoke_llm_with_timeout(llm_with_tools, messages)
            analysis = _parse_analysis(repair_response.content)
            if analysis is None:
                analysis = _fallback_analysis(response.content)
        yield StreamChunk(type="final", content=response.content, analysis=analysis)
    except Exception as exc:
        logger.error("Failed to parse final analysis: %s", exc)
        yield StreamChunk(type="error", content=f"Failed to parse analysis: {str(exc)}")
