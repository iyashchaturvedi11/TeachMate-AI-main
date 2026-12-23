import uuid
import json
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session as DBSession

from ..models.teaching import TeachingSession, TeachingInteraction
from ..schemas.teaching import (
    TeachingState, TeacherMessage, ProgressInfo, QuestionInfo,
    EvaluationResult, AdaptationInfo,
)
from ..services.evaluation_service import evaluate_answer
from ..services.adaptation_service import generate_adaptation, generate_follow_up_question
from ..prompts.teaching import get_introduction_prompt, get_completion_prompt
from ..services.ai_service import get_provider
from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LLM_BASE_URL, validate_llm_config

logger = logging.getLogger(__name__)

MAX_ADAPTATION_ATTEMPTS = 3


def create_teaching_session(
    db: DBSession,
    lesson_plan: Dict[str, Any],
    document_id: Optional[int] = None,
    document_context: Optional[str] = None,
    source_pages: Optional[List[int]] = None,
    learner_id: Optional[int] = None,
) -> TeacherMessage:
    session_key = uuid.uuid4().hex[:16]
    sections = lesson_plan.get("sections", [])
    if not sections:
        raise ValueError("Lesson plan has no sections to teach")

    topic = lesson_plan.get("title", "Untitled Lesson")
    language = lesson_plan.get("language", "English")

    first_section = sections[0]
    section_states = {}
    for i, section in enumerate(sections):
        section_states[str(i)] = {
            "attempts": 0,
            "status": "pending",
            "concept": section.get("concept", ""),
        }

    teaching_session = TeachingSession(
        session_key=session_key,
        learner_id=learner_id,
        document_id=document_id,
        topic=topic,
        language=language,
        sections=sections,
        document_context=document_context or "",
        source_pages=source_pages or [],
        state=TeachingState.EXPLAINING.value,
        current_section_index=0,
        current_concept=first_section.get("concept", ""),
        concepts_taught=[first_section.get("concept", "")],
        concepts_understood=[],
        concepts_needing_practice=[],
        section_states=section_states,
        adaptation_count=0,
        interaction_count=0,
    )
    db.add(teaching_session)
    db.commit()
    db.refresh(teaching_session)

    teacher_message = _generate_introduction_for_section(
        first_section, 0, language,
    )

    _save_interaction(
        db, teaching_session.id, "teacher", teacher_message,
        section_id=1, concept=first_section.get("concept", ""),
    )

    follow_up = generate_follow_up_question(
        concept=first_section.get("concept", ""),
        explanation=first_section.get("concept", ""),
        context=f"Beginning of lesson. Topic: {topic}",
        attempt_number=1,
        document_context=document_context or "",
        language=language,
    )

    question = QuestionInfo(
        text=follow_up["question"],
        type=follow_up.get("type", "conceptual"),
        expected_concept=follow_up.get("expected_concept", first_section.get("concept", "")),
    )

    _save_interaction(
        db, teaching_session.id, "teacher_question",
        question.text,
        section_id=1, concept=first_section.get("concept", ""),
        interaction_type=question.type,
    )

    teaching_session.state = TeachingState.QUESTIONING.value
    db.commit()

    return TeacherMessage(
        session_id=session_key,
        state=TeachingState.QUESTIONING,
        section_id=1,
        section_title=first_section.get("title", ""),
        concept=first_section.get("concept", ""),
        visual_type=first_section.get("visual_type", ""),
        teacher_message=teacher_message,
        question=question,
        progress=ProgressInfo(
            current_section=1,
            total_sections=len(sections),
            current_section_title=first_section.get("title", ""),
            concepts_understood=0,
            concepts_needing_practice=0,
            questions_answered=0,
            adaptations_used=0,
        ),
    )


def get_teaching_state(
    db: DBSession, session_key: str
) -> Optional[TeacherMessage]:
    teaching_session = _get_session(db, session_key)
    if not teaching_session:
        return None

    sections = teaching_session.sections or []
    idx = teaching_session.current_section_index
    current_section = sections[idx] if idx < len(sections) else {}
    language = teaching_session.language or "English"

    interactions = (
        db.query(TeachingInteraction)
        .filter(TeachingInteraction.session_id == teaching_session.id)
        .order_by(TeachingInteraction.created_at)
        .all()
    )

    last_teacher_msg = ""
    last_question = None
    for interaction in interactions:
        if interaction.role == "teacher":
            last_teacher_msg = interaction.message
        elif interaction.role == "teacher_question":
            last_question = QuestionInfo(
                text=interaction.message,
                type=interaction.interaction_type or "conceptual",
                expected_concept=interaction.concept or teaching_session.current_concept or "",
            )

    return TeacherMessage(
        session_id=session_key,
        state=TeachingState(teaching_session.state),
        section_id=idx + 1,
        section_title=current_section.get("title", ""),
        concept=teaching_session.current_concept or "",
        visual_type=current_section.get("visual_type", ""),
        teacher_message=last_teacher_msg,
        question=last_question,
        progress=ProgressInfo(
            current_section=idx + 1,
            total_sections=len(sections),
            current_section_title=current_section.get("title", ""),
            concepts_understood=len(teaching_session.concepts_understood or []),
            concepts_needing_practice=len(teaching_session.concepts_needing_practice or []),
            questions_answered=teaching_session.interaction_count or 0,
            adaptations_used=teaching_session.adaptation_count or 0,
        ),
    )


def submit_answer(
    db: DBSession, session_key: str, student_answer: str
) -> TeacherMessage:
    teaching_session = _get_session(db, session_key)
    if not teaching_session:
        raise ValueError("Teaching session not found")

    if teaching_session.state == TeachingState.COMPLETED.value:
        raise ValueError("Teaching session is already completed")

    sections = teaching_session.sections or []
    idx = teaching_session.current_section_index
    current_section = sections[idx] if idx < len(sections) else {}
    language = teaching_session.language or "English"
    document_context = teaching_session.document_context or ""
    concept = current_section.get("concept", "")

    section_states = dict(teaching_session.section_states or {})
    section_key = str(idx)
    section_state = dict(section_states.get(section_key, {}))
    if not section_state:
        section_state = {"attempts": 0, "status": "pending", "concept": concept}
    attempt_number = int(section_state.get("attempts", 0)) + 1
    section_state["attempts"] = attempt_number

    explanation = current_section.get("concept", "")
    question_text = ""
    expected_concept = ""

    interactions = (
        db.query(TeachingInteraction)
        .filter(TeachingInteraction.session_id == teaching_session.id)
        .order_by(TeachingInteraction.created_at.desc())
        .all()
    )
    for interaction in interactions:
        if interaction.role == "teacher_question":
            question_text = interaction.message
            expected_concept = interaction.concept or concept
            break

    _save_interaction(
        db, teaching_session.id, "student", student_answer,
        section_id=idx + 1, concept=concept,
    )

    teaching_session.interaction_count = (teaching_session.interaction_count or 0) + 1

    evaluation = evaluate_answer(
        concept=concept,
        explanation=explanation,
        question=question_text,
        expected_concept=expected_concept,
        student_answer=student_answer,
        document_context=document_context,
        language=language,
    )

    concepts_understood = list(teaching_session.concepts_understood or [])
    concepts_needing_practice = list(teaching_session.concepts_needing_practice or [])
    sections_total = len(sections)
    current_section_title = current_section.get("title", "")

    if evaluation.correctness.value == "correct":
        section_state["status"] = "understood"
        section_states[section_key] = section_state
        teaching_session.section_states = section_states

        if concept not in concepts_understood:
            concepts_understood.append(concept)
        teaching_session.concepts_understood = concepts_understood

        _save_interaction(
            db, teaching_session.id, "teacher_evaluation",
            evaluation.feedback,
            section_id=idx + 1, concept=concept,
            correctness=evaluation.correctness.value,
            feedback=evaluation.feedback,
        )

        db.commit()

        return _advance_or_complete(
            db, teaching_session, sections, idx, language,
            concepts_understood, concepts_needing_practice,
            evaluation=evaluation,
        )

    if evaluation.correctness.value == "partially_correct":
        section_state["status"] = "partial"
        section_states[section_key] = section_state
        teaching_session.section_states = section_states
        db.commit()

        _save_interaction(
            db, teaching_session.id, "teacher_evaluation",
            evaluation.feedback,
            section_id=idx + 1, concept=concept,
            correctness=evaluation.correctness.value,
            feedback=evaluation.feedback,
        )

        missing = evaluation.missing_concepts
        adapted = generate_adaptation(
            concept=concept,
            original_explanation=explanation,
            question=question_text,
            expected_concept=expected_concept,
            student_answer=student_answer,
            misconception_description=(
                evaluation.misconception.description if evaluation.misconception else None
            ),
            missing_concepts=missing,
            attempt_number=attempt_number,
            document_context=document_context,
            language=language,
        )

        teaching_session.adaptation_count = (teaching_session.adaptation_count or 0) + 1

        adapted_explanation = adapted.get("explanation", "")
        adaptation = AdaptationInfo(
            strategy=adapted.get("strategy", "targeted_clarification"),
            reason=adapted.get("reason", ""),
            explanation=adapted_explanation,
        )

        _save_interaction(
            db, teaching_session.id, "teacher_adaptation",
            adapted_explanation,
            section_id=idx + 1, concept=concept,
            adaptation_strategy=adapted.get("strategy"),
        )

        follow_up_q = generate_follow_up_question(
            concept=concept,
            explanation=adapted_explanation,
            context=f"Student was partially correct. Missing: {', '.join(missing) if missing else 'some details'}",
            attempt_number=attempt_number,
            document_context=document_context,
            language=language,
        )

        question = QuestionInfo(
            text=follow_up_q["question"],
            type=follow_up_q.get("type", "conceptual"),
            expected_concept=follow_up_q.get("expected_concept", expected_concept),
        )

        _save_interaction(
            db, teaching_session.id, "teacher_question",
            question.text,
            section_id=idx + 1, concept=concept,
            interaction_type=question.type,
        )

        db.commit()

        return TeacherMessage(
            session_id=session_key,
            state=TeachingState.ADAPTING,
            section_id=idx + 1,
            section_title=current_section_title,
            concept=concept,
            visual_type=current_section.get("visual_type", ""),
            teacher_message=adapted_explanation,
            question=question,
            feedback=evaluation.feedback,
            evaluation=evaluation,
            adaptation=adaptation,
            progress=ProgressInfo(
                current_section=idx + 1,
                total_sections=sections_total,
                current_section_title=current_section_title,
                concepts_understood=len(concepts_understood),
                concepts_needing_practice=len(concepts_needing_practice),
                questions_answered=teaching_session.interaction_count or 0,
                adaptations_used=teaching_session.adaptation_count or 0,
            ),
        )

    # Incorrect answer path
    if attempt_number >= MAX_ADAPTATION_ATTEMPTS:
        section_state["status"] = "needs_practice"
        section_states[section_key] = section_state
        teaching_session.section_states = section_states

        if concept not in concepts_needing_practice:
            concepts_needing_practice.append(concept)
        teaching_session.concepts_needing_practice = concepts_needing_practice

        _save_interaction(
            db, teaching_session.id, "teacher_evaluation",
            evaluation.feedback,
            section_id=idx + 1, concept=concept,
            correctness=evaluation.correctness.value,
            feedback=evaluation.feedback,
        )

        teaching_session.state = TeachingState.CONTINUING.value
        db.commit()

        return _advance_or_complete(
            db, teaching_session, sections, idx, language,
            concepts_understood, concepts_needing_practice,
            note="needs_practice",
            evaluation=evaluation,
        )

    section_state["status"] = "attempting"
    section_states[section_key] = section_state
    teaching_session.section_states = section_states
    db.commit()

    _save_interaction(
        db, teaching_session.id, "teacher_evaluation",
        evaluation.feedback,
        section_id=idx + 1, concept=concept,
        correctness=evaluation.correctness.value,
        feedback=evaluation.feedback,
    )

    adapted = generate_adaptation(
        concept=concept,
        original_explanation=explanation,
        question=question_text,
        expected_concept=expected_concept,
        student_answer=student_answer,
        misconception_description=(
            evaluation.misconception.description if evaluation.misconception else None
        ),
        missing_concepts=evaluation.missing_concepts,
        attempt_number=attempt_number,
        document_context=document_context,
        language=language,
    )

    teaching_session.adaptation_count = (teaching_session.adaptation_count or 0) + 1

    adapted_explanation = adapted.get("explanation", "")
    adaptation = AdaptationInfo(
        strategy=adapted.get("strategy", "simpler_explanation"),
        reason=adapted.get("reason", ""),
        explanation=adapted_explanation,
    )

    _save_interaction(
        db, teaching_session.id, "teacher_adaptation",
        adapted_explanation,
        section_id=idx + 1, concept=concept,
        adaptation_strategy=adapted.get("strategy"),
    )

    follow_up_q = generate_follow_up_question(
        concept=concept,
        explanation=adapted_explanation,
        context=f"Student was incorrect. Misconception: {evaluation.misconception.description if evaluation.misconception else 'unknown'}",
        attempt_number=attempt_number,
        document_context=document_context,
        language=language,
    )

    question = QuestionInfo(
        text=follow_up_q["question"],
        type=follow_up_q.get("type", "conceptual"),
        expected_concept=follow_up_q.get("expected_concept", expected_concept),
    )

    _save_interaction(
        db, teaching_session.id, "teacher_question",
        question.text,
        section_id=idx + 1, concept=concept,
        interaction_type=question.type,
    )

    db.commit()

    return TeacherMessage(
        session_id=session_key,
        state=TeachingState.ADAPTING,
        section_id=idx + 1,
        section_title=current_section_title,
        concept=concept,
        visual_type=current_section.get("visual_type", ""),
        teacher_message=adapted_explanation,
        question=question,
        feedback=evaluation.feedback,
        evaluation=evaluation,
        adaptation=adaptation,
        progress=ProgressInfo(
            current_section=idx + 1,
            total_sections=sections_total,
            current_section_title=current_section_title,
            concepts_understood=len(concepts_understood),
            concepts_needing_practice=len(concepts_needing_practice),
            questions_answered=teaching_session.interaction_count or 0,
            adaptations_used=teaching_session.adaptation_count or 0,
        ),
    )


def _advance_or_complete(
    db: DBSession,
    teaching_session: TeachingSession,
    sections: List[Dict],
    current_idx: int,
    language: str,
    concepts_understood: List[str],
    concepts_needing_practice: List[str],
    note: str = "",
    evaluation=None,
) -> TeacherMessage:
    next_idx = current_idx + 1
    sections_total = len(sections)
    session_key = teaching_session.session_key

    if next_idx >= sections_total:
        teaching_session.state = TeachingState.COMPLETED.value
        db.commit()

        completion_msg = _generate_completion(
            teaching_session, concepts_understood,
            concepts_needing_practice, language,
        )

        _save_interaction(
            db, teaching_session.id, "teacher", completion_msg,
            section_id=sections_total,
        )

        db.commit()

        return TeacherMessage(
            session_id=session_key,
            state=TeachingState.COMPLETED,
            section_id=sections_total,
            section_title=sections[-1].get("title", "") if sections else "",
            concept="",
            visual_type="",
            teacher_message=completion_msg,
            feedback=(evaluation.feedback if evaluation else None),
            evaluation=evaluation,
            adaptation=None,
            progress=ProgressInfo(
                current_section=sections_total,
                total_sections=sections_total,
                current_section_title="Completed",
                concepts_understood=len(concepts_understood),
                concepts_needing_practice=len(concepts_needing_practice),
                questions_answered=teaching_session.interaction_count or 0,
                adaptations_used=teaching_session.adaptation_count or 0,
            ),
        )

    next_section = sections[next_idx]
    next_concept = next_section.get("concept", "")

    teaching_session.current_section_index = next_idx
    teaching_session.current_concept = next_concept
    teaching_session.state = TeachingState.EXPLAINING.value

    if next_concept not in (teaching_session.concepts_taught or []):
        taught = list(teaching_session.concepts_taught or [])
        taught.append(next_concept)
        teaching_session.concepts_taught = taught

    section_states = dict(teaching_session.section_states or {})
    section_states[str(next_idx)] = {
        "attempts": 0,
        "status": "pending",
        "concept": next_concept,
    }
    teaching_session.section_states = section_states
    db.commit()

    teacher_intro = _generate_introduction_for_section(
        next_section, next_idx, language,
    )

    _save_interaction(
        db, teaching_session.id, "teacher", teacher_intro,
        section_id=next_idx + 1, concept=next_concept,
    )

    teaching_session.state = TeachingState.QUESTIONING.value
    db.commit()

    follow_up_q = generate_follow_up_question(
        concept=next_concept,
        explanation=next_section.get("concept", ""),
        context=f"Starting section {next_idx + 1} of {sections_total}. Topic: {next_section.get('title', '')}",
        attempt_number=1,
        document_context=teaching_session.document_context or "",
        language=language,
    )

    question = QuestionInfo(
        text=follow_up_q["question"],
        type=follow_up_q.get("type", "conceptual"),
        expected_concept=follow_up_q.get("expected_concept", next_concept),
    )

    _save_interaction(
        db, teaching_session.id, "teacher_question",
        question.text,
        section_id=next_idx + 1, concept=next_concept,
        interaction_type=question.type,
    )

    db.commit()

    adaptation_note = ""
    if note == "needs_practice":
        adaptation_note = " (Some earlier concepts need more practice - we'll continue for now.)"

    return TeacherMessage(
        session_id=session_key,
        state=TeachingState.QUESTIONING,
        section_id=next_idx + 1,
        section_title=next_section.get("title", ""),
        concept=next_concept,
        visual_type=next_section.get("visual_type", ""),
        teacher_message=teacher_intro + adaptation_note,
        question=question,
        feedback=(evaluation.feedback if evaluation else None),
        evaluation=evaluation,
        adaptation=None,
        progress=ProgressInfo(
            current_section=next_idx + 1,
            total_sections=sections_total,
            current_section_title=next_section.get("title", ""),
            concepts_understood=len(concepts_understood),
            concepts_needing_practice=len(concepts_needing_practice),
            questions_answered=teaching_session.interaction_count or 0,
            adaptations_used=teaching_session.adaptation_count or 0,
        ),
    )


def _get_session(db: DBSession, session_key: str) -> Optional[TeachingSession]:
    return (
        db.query(TeachingSession)
        .filter(TeachingSession.session_key == session_key)
        .first()
    )


def _generate_introduction_for_section(
    section: Dict[str, Any], section_idx: int, language: str,
) -> str:
    validate_llm_config()
    provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)

    prompt = get_introduction_prompt(
        section_title=section.get("title", ""),
        concept=section.get("concept", ""),
        explanation_goal=section.get("explanation_goal", ""),
        example=section.get("example", ""),
        visual_type=section.get("visual_type", ""),
        language=language,
    )

    try:
        raw = provider.generate(prompt)
        data = _extract_json(raw)
        return data.get("teacher_message", f"Let's learn about {section.get('concept', 'this concept')}.")
    except Exception as e:
        logger.warning(f"Introduction generation failed: {e}")
        return (
            f"Now we'll cover: {section.get('title', 'the next topic')}. "
            f"{section.get('concept', '')} "
            f"For example: {section.get('example', '')}"
        )


def _generate_completion(
    teaching_session: TeachingSession,
    concepts_understood: List[str],
    concepts_needing_practice: List[str],
    language: str,
) -> str:
    validate_llm_config()
    provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)

    prompt = get_completion_prompt(
        concepts_understood=concepts_understood,
        concepts_needing_practice=concepts_needing_practice,
        total_questions=teaching_session.interaction_count or 0,
        total_adaptations=teaching_session.adaptation_count or 0,
        topic=teaching_session.topic,
        language=language,
    )

    try:
        raw = provider.generate(prompt)
        data = _extract_json(raw)
        return data.get("teacher_message", "The lesson is complete.")
    except Exception as e:
        logger.warning(f"Completion message generation failed: {e}")
        msg = "That completes this lesson."
        if concepts_understood:
            msg += f" You understood: {', '.join(concepts_understood)}."
        if concepts_needing_practice:
            msg += f" These topics could use more practice: {', '.join(concepts_needing_practice)}."
        return msg


def _save_interaction(
    db: DBSession,
    session_id: int,
    role: str,
    message: str,
    section_id: Optional[int] = None,
    concept: Optional[str] = None,
    interaction_type: Optional[str] = None,
    correctness: Optional[str] = None,
    feedback: Optional[str] = None,
    adaptation_strategy: Optional[str] = None,
) -> TeachingInteraction:
    interaction = TeachingInteraction(
        session_id=session_id,
        role=role,
        message=message,
        section_id=section_id,
        concept=concept,
        interaction_type=interaction_type,
        correctness=correctness,
        feedback=feedback,
        adaptation_strategy=adaptation_strategy,
    )
    db.add(interaction)
    db.flush()
    return interaction


def _extract_json(raw: str) -> Dict[str, Any]:
    text = raw.strip()
    if not text:
        raise ValueError("Empty response")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"No JSON in: {text[:200]}")
    return json.loads(text[start:end + 1])