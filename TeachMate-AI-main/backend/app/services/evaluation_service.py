import json
import logging
from typing import Dict, Any, Optional

from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LLM_BASE_URL, validate_llm_config
from ..services.ai_service import get_provider
from ..prompts.teaching import get_evaluation_prompt
from ..schemas.teaching import EvaluationResult, MisconceptionInfo, CorrectnessLevel

logger = logging.getLogger(__name__)

MAX_EVAL_RETRIES = 2


def evaluate_answer(
    concept: str,
    explanation: str,
    question: str,
    expected_concept: str,
    student_answer: str,
    document_context: str = "",
    language: str = "English",
) -> EvaluationResult:
    validate_llm_config()
    provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)

    prompt = get_evaluation_prompt(
        concept=concept,
        explanation=explanation,
        question=question,
        expected_concept=expected_concept,
        student_answer=student_answer,
        document_context=document_context,
        language=language,
    )

    last_error = None
    for attempt in range(MAX_EVAL_RETRIES):
        try:
            raw = provider.generate(prompt)
            result = _parse_evaluation(raw)
            return result
        except Exception as e:
            last_error = e
            logger.warning(f"Evaluation attempt {attempt + 1} failed: {e}")

    logger.error(f"All evaluation attempts failed. Last error: {last_error}")
    return EvaluationResult(
        correctness=CorrectnessLevel.incorrect,
        confidence=0.3,
        reasoning_quality="weak",
        misconception=None,
        missing_concepts=[],
        feedback="I had trouble evaluating your answer. Could you try rephrasing?",
        recommended_action="adapt",
    )


def _parse_evaluation(raw: str) -> EvaluationResult:
    data = _extract_json(raw)

    correctness_str = data.get("correctness", "incorrect")
    try:
        correctness = CorrectnessLevel(correctness_str)
    except ValueError:
        correctness = CorrectnessLevel.incorrect

    confidence = float(data.get("confidence", 0.5))
    confidence = max(0.0, min(1.0, confidence))

    reasoning_quality = data.get("reasoning_quality", "unknown")

    misconception_raw = data.get("misconception")
    misconception = None
    if isinstance(misconception_raw, dict) and misconception_raw.get("detected"):
        misconception = MisconceptionInfo(
            detected=True,
            description=misconception_raw.get("description"),
            related_concept=misconception_raw.get("related_concept"),
        )

    missing_concepts = data.get("missing_concepts", [])
    if not isinstance(missing_concepts, list):
        missing_concepts = []

    feedback = data.get("feedback", "")
    recommended_action = data.get("recommended_action", "continue")

    return EvaluationResult(
        correctness=correctness,
        confidence=confidence,
        reasoning_quality=reasoning_quality,
        misconception=misconception,
        missing_concepts=missing_concepts,
        feedback=feedback,
        recommended_action=recommended_action,
    )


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
