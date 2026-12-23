import json
from .ai_service import get_provider
import logging

logger = logging.getLogger(__name__)


def generate_lesson_plan(
    learner_profile,
    topic: str,
    level: str,
    language: str,
    duration_minutes: int,
    objective: str,
    teaching_style: str,
    context=None,
    source_pages=None,
    grounded: bool = False,
):
    from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LLM_BASE_URL, validate_llm_config

    validate_llm_config()

    provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)

    from ..prompts.lesson_planner import get_lesson_planner_prompt
    prompt = get_lesson_planner_prompt(
        topic, level, language, duration_minutes, objective, teaching_style,
        context=context, source_pages=source_pages, grounded=grounded,
    )

    try:
        raw = provider.generate(prompt)
        return parse_and_validate_lesson_plan(raw)
    except (ValueError, json.JSONDecodeError) as first_error:
        logger.warning(f"First AI response invalid, retrying once: {first_error}")
        raw = provider.generate(prompt)
        return parse_and_validate_lesson_plan(raw)


def parse_and_validate_lesson_plan(raw: str):
    data = _parse_json(raw)
    errors = validate_structure(data)
    if errors:
        raise ValueError(f"AI response failed validation: {'; '.join(errors)}")
    return data


def _parse_json(raw: str):
    if not raw or not raw.strip():
        raise ValueError("AI returned an empty response")
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("AI returned invalid JSON")


def validate_structure(data) -> list:
    errors = []
    if not isinstance(data, dict):
        errors.append("response must be a JSON object")
        return errors
    for field in ["title", "overview", "target_level", "language", "duration_minutes", "learning_objectives", "sections"]:
        if field not in data:
            errors.append(f"missing required field: {field}")
    if "learning_objectives" in data and not isinstance(data["learning_objectives"], list):
        errors.append("learning_objectives must be a list")
    if "sections" in data and isinstance(data["sections"], list):
        for i, section in enumerate(data["sections"]):
            if not isinstance(section, dict):
                errors.append(f"section {i} must be an object")
                continue
            for field in ["section_id", "title", "duration_minutes", "concept", "explanation_goal", "example", "visual_type", "interaction"]:
                if field not in section:
                    errors.append(f"section {i} missing field: {field}")
            interaction = section.get("interaction")
            if not isinstance(interaction, dict):
                errors.append(f"section {i} interaction must be an object")
                continue
            for field in ["type", "question", "expected_concept"]:
                if interaction.get(field) is None:
                    errors.append(f"section {i} interaction missing field: {field}")
    return errors
