import json

LEVEL_GUIDELINES = {
    "beginner": (
        "Use simple terminology. Introduce prerequisites when necessary. "
        "Prefer analogies and everyday examples. Avoid unnecessary technical depth."
    ),
    "intermediate": (
        "Use moderate technical terminology. Include practical examples. "
        "Connect concepts together."
    ),
    "advanced": (
        "Use technical terminology. Include deeper explanations. "
        "Include mathematical or implementation details when relevant."
    )
}

TIME_GUIDELINES = {
    "short": "Under 10 minutes: focus only on the most important concepts. Very concise lesson.",
    "medium": "10-20 minutes: cover important concepts, include examples, include at least one interaction.",
    "long": "30+ minutes: cover concepts progressively, include examples, multiple interactions, assessment preparation."
}

STYLE_GUIDELINES = {
    "Simple Examples": "Use everyday, relatable examples extensively to make concepts intuitive.",
    "Visual": "Heavily emphasize visual representations and spatial understanding.",
    "Practical": "Anchor teaching in real-world applications and hands-on exercises.",
    "Interview": "Use a question-and-answer teaching approach, guiding discovery through questions.",
    "Conceptual": "Focus on underlying principles, connections between ideas, and the 'why'."
}

def get_duration_bucket(duration_minutes: int) -> str:
    if duration_minutes < 10:
        return "short"
    elif duration_minutes <= 20:
        return "medium"
    else:
        return "long"

def get_lesson_planner_prompt(
    topic: str,
    level: str,
    language: str,
    duration_minutes: int,
    objective: str,
    teaching_style: str,
    context: str | None = None,
    source_pages: list[str] | list[int] | None = None,
    grounded: bool = False,
) -> str:
    level_guideline = LEVEL_GUIDELINES.get(level.lower(), LEVEL_GUIDELINES["beginner"])
    time_guideline = TIME_GUIDELINES[get_duration_bucket(duration_minutes)]
    style_guideline = STYLE_GUIDELINES.get(teaching_style, STYLE_GUIDELINES["Simple Examples"])

    context_block = ""
    grounding_instructions = ""
    source_json = ""

    if context:
        context_block = (
            "RELEVANT DOCUMENT CONTEXT (from the student's uploaded educational material):\n"
            f"{context}\n\n"
        )
        if source_pages:
            pages = ", ".join(str(p) for p in sorted(source_pages))
            source_json = f',\n  "source_pages": [{pages}]'
        grounding_instructions = f"""
DOCUMENT GROUNDING REQUIREMENTS:
- The RELEVANT DOCUMENT CONTEXT above is the PRIMARY source for document-specific information.
- Base the lesson's facts, examples, and concepts on the supplied context.
- Do NOT invent facts that are not supported by the retrieved context.
- If the context does not contain enough information to cover the topic, explicitly state in the overview that
  the uploaded material does not provide enough information about this topic.
- Use examples that are supported by the material when possible.
"""
    elif grounded:
        grounding_instructions = """GROUNDING NOTE:
This lesson is requested from an uploaded document, but no relevant context was found.
State clearly in the overview that the uploaded material does not contain enough
information about this topic, and do not claim the lesson comes from the document.
"""

    prompt = f"""You are an expert adaptive AI teacher planning a real lesson for a student.
You must act like a human teacher preparing a structured lesson plan.

TOPIC: {topic}
LEARNER LEVEL: {level}
LANGUAGE: {language}
AVAILABLE TIME: {duration_minutes} minutes
LEARNING OBJECTIVE: {objective}
TEACHING STYLE PREFERENCE: {teaching_style}

LEVEL GUIDELINES:
{level_guideline}

TIME GUIDELINES:
{time_guideline}

TEACHING STYLE GUIDELINES:
{style_guideline}

{context_block}{grounding_instructions}
CRITICAL REQUIREMENTS:
1. ALL text (title, overview, objectives, section titles, concepts, examples, questions) MUST be written in {language}.
2. You are producing a TEACHING PLAN, not a generic explanation. For each section you MUST decide:
   - What to teach first and the logical order.
   - What prerequisite knowledge the student needs.
   - How to explain the concept.
   - What concrete example to use.
   - What visual could help the student.
   - When to ask an interaction question and what concept it tests.
3. The total of section durations should approximately equal {duration_minutes} minutes.
4. The number of sections should scale with available time (few for short lessons, more for longer ones).
5. Do not fabricate facts. Keep content accurate for the given level.

Return ONLY a valid JSON object with this EXACT structure (no markdown, no extra text):
{{
  "title": "string",
  "overview": "string (2-3 sentences)",
  "target_level": "{level}",
  "language": "{language}",
  "duration_minutes": {duration_minutes},
  "learning_objectives": ["string", "string"],
  "sections": [
    {{
      "section_id": 1,
      "title": "string",
      "duration_minutes": int,
      "concept": "string",
      "explanation_goal": "string",
      "example": "string",
      "visual_type": "string",
      "interaction": {{
        "type": "question",
        "question": "string",
        "expected_concept": "string"
      }}
    }}
  ]{source_json}
}}"""

    return prompt
