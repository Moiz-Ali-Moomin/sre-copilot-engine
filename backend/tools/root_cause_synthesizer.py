"""
AI DevOps Incident Copilot — Root Cause Synthesizer Tool.

Aggregates context from other tools and synthesizes a root cause
determination using LLM reasoning.
"""



import json
import logging
from typing import Any, Dict

from langchain_core.tools import tool

logger = logging.getLogger("copilot.tools.root_cause_synthesizer")


@tool
async def synthesize_root_cause(
    context: str,
) -> Dict[str, Any]:
    """
    Synthesize a root cause analysis from aggregated incident context.

    Takes the combined output from log analysis, YAML validation,
    runbook search, and severity classification, then reasons about
    the most likely root cause.

    Use this tool as the final step after gathering evidence from the
    other tools, to produce a coherent root cause determination.

    Args:
        context: Combined context string containing all tool outputs
                 and the original user query.

    Returns:
        Root cause synthesis with contributing factors, timeline,
        and confidence assessment.
    """
    import asyncio
    from langchain_openai import ChatOpenAI
    from config.settings import get_settings

    settings = get_settings()

    llm = ChatOpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
        temperature=0.1,
    )

    synthesis_prompt = f"""You are a senior Site Reliability Engineer performing root cause analysis.

Given the following incident context (including log analysis, YAML validation results,
runbook matches, and severity classification), synthesize a root cause determination.

INCIDENT CONTEXT:
{context}

Provide your analysis in the following JSON format:
{{
    "root_cause": "Clear, concise statement of the root cause",
    "contributing_factors": ["factor1", "factor2", ...],
    "evidence_chain": ["evidence1 -> leads to -> evidence2", ...],
    "affected_components": ["component1", "component2", ...],
    "blast_radius": "Description of impact scope",
    "timeline_hypothesis": "Hypothesis of how the incident unfolded",
    "confidence_assessment": "Why you are confident or uncertain in this analysis"
}}

Return ONLY valid JSON, no markdown formatting."""

    # C4: Use async LLM call with timeout to avoid blocking the event loop
    response = await asyncio.wait_for(llm.ainvoke(synthesis_prompt), timeout=120)
    content = response.content.strip()

    # Parse the LLM response
    try:
        # Handle potential markdown code blocks
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()

        result = json.loads(content)
    except json.JSONDecodeError:
        logger.warning("Failed to parse LLM root cause output as JSON")
        result = {
            "root_cause": content,
            "contributing_factors": [],
            "evidence_chain": [],
            "affected_components": [],
            "blast_radius": "Unknown",
            "timeline_hypothesis": "Unable to determine timeline",
            "confidence_assessment": "Low — failed to parse structured output",
        }

    return result
