import json
import logging
from typing import Dict, Any, List, Optional

from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LLM_BASE_URL, validate_llm_config
from ..services.ai_service import get_provider
from ..prompts.teaching import get_adaptation_prompt, get_follow_up_question_prompt

logger = logging.getLogger(__name__)

MAX_ADAPT_RETRIES = 2


def generate_adaptation(
    concept: str,
    original_explanation: str,
    question: str,
    expected_concept: str,
    student_answer: str,
    misconception_description: Optional[str],
    missing_concepts: List[str],
    attempt_number: int,
    document_context: str = "",
    language: str = "English",
) -> Dict[str, Any]:
    validate_llm_config()
    provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)

    prompt = get_adaptation_prompt(
        concept=concept,
        original_explanation=original_explanation,
        question=question,
        expected_concept=expected_concept,
        student_answer=student_answer,
        misconception_description=misconception_description or "",
        missing_concepts=missing_concepts,
        attempt_number=attempt_number,
        document_context=document_context,
        language=language,
    )

    last_error = None
    for attempt in range(MAX_ADAPT_RETRIES):
        try:
            raw = provider.generate(prompt)
            return _parse_adaptation(raw)
        except Exception as e:
            last_error = e
            logger.warning(f"Adaptation attempt {attempt + 1} failed: {e}")

    logger.error(f"All adaptation attempts failed. Last error: {last_error}")
    return {
        "strategy": "simpler_explanation",
        "reason": "LLM failure, providing basic fallback",
        "explanation": f"Let's try a simpler way to think about {concept}. "
                       f"Could you tell me what part is unclear to you?",
        "follow_up_question": f"What specifically about {concept} would you like me to explain differently?",
    }


def generate_follow_up_question(
    concept: str,
    explanation: str,
    context: str,
    attempt_number: int,
    document_context: str = "",
    language: str = "English",
) -> Dict[str, Any]:
    validate_llm_config()
    provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)

    prompt = get_follow_up_question_prompt(
        concept=concept,
        explanation=explanation,
        context=context,
        attempt_number=attempt_number,
        document_context=document_context,
        language=language,
    )

    last_error = None
    for attempt in range(MAX_ADAPT_RETRIES):
        try:
            raw = provider.generate(prompt)
            return _parse_follow_up_question(raw)
        except Exception as e:
            last_error = e
            logger.warning(f"Follow-up question attempt {attempt + 1} failed: {e}")

    logger.error(f"All follow-up question attempts failed. Last error: {last_error}")
    return {
        "question": f"Can you explain what you understand about {concept}?",
        "type": "conceptual",
        "expected_concept": concept,
    }


def _parse_adaptation(raw: str) -> Dict[str, Any]:
    data = _extract_json(raw)
    return {
        "strategy": data.get("strategy", "simpler_explanation"),
        "reason": data.get("reason", ""),
        "explanation": data.get("explanation", ""),
        "follow_up_question": data.get("follow_up_question", ""),
    }


def _parse_follow_up_question(raw: str) -> Dict[str, Any]:
    data = _extract_json(raw)
    return {
        "question": data.get("question", ""),
        "type": data.get("type", "conceptual"),
        "expected_concept": data.get("expected_concept", ""),
    }


def _extract_json(raw: str) -> Dict[str, Any]:
    text = raw.strip()
    if not text:
        raise ValueError("Empty response from AI")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"No JSON object found in response: {text[:200]}")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        raise ValueError(f"Malformed JSON in response: {text[start:start + 200]}")
