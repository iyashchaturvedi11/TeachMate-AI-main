from ..prompts.lesson_planner import get_lesson_planner_prompt
import logging

logger = logging.getLogger(__name__)

class AIProvider:
    def generate(self, prompt: str, timeout: float = 60.0, max_retries: int = 1) -> str:
        raise NotImplementedError


class OpenRouterProvider(AIProvider):
    """OpenAI-compatible client pointed at the OpenRouter API."""

    def __init__(self, api_key: str, model: str, base_url: str):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

    def generate(self, prompt: str, timeout: float = 60.0, max_retries: int = 1) -> str:
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=timeout,
                max_retries=max_retries,
            )
            logger.info(f"Calling OpenRouter model={self.model}")
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert adaptive AI teacher. Return only valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
            )
            if not response.choices:
                raise ValueError("OpenRouter returned no choices")
            message = response.choices[0].message
            if message is None or message.content is None:
                raise ValueError("OpenRouter returned an empty message (content is None)")
            content = message.content
            logger.info(f"OpenRouter response received, length={len(content)}")
            return content
        except Exception as e:
            logger.error(f"OpenRouter call failed: {type(e).__name__}: {e}")
            raise RuntimeError(f"OpenRouter call failed: {str(e)}")


class MockProvider(AIProvider):
    def generate(self, prompt: str, timeout: float = 60.0, max_retries: int = 1) -> str:
        return get_mock_lesson_plan()


PLACEHOLDER_KEYS = {"your_api_key_here", "your_openrouter_key", "your_did_key", "replace_me", "sk-placeholder"}


def _key_is_configured(api_key: str) -> bool:
    if not api_key:
        return False
    return api_key.strip() not in PLACEHOLDER_KEYS


def get_provider(provider_name: str, api_key: str, model: str, base_url: str) -> AIProvider:
    provider = (provider_name or "").lower()

    if provider == "mock":
        return MockProvider()

    if not _key_is_configured(api_key):
        raise ValueError("LLM_API_KEY not configured")

    if provider in ("openrouter", "openai"):
        return OpenRouterProvider(api_key.strip(), model.strip(), base_url)

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider_name}")


def get_mock_lesson_plan() -> str:
    return """{
      "title": "Introduction to Newton's Laws",
      "overview": "This lesson introduces you to the three laws of motion that describe how objects move and interact, using everyday examples to build a strong foundation.",
      "target_level": "beginner",
      "language": "English",
      "duration_minutes": 10,
      "learning_objectives": [
        "State Newton's three laws of motion",
        "Explain the concept of inertia with a real example",
        "Describe how force relates to acceleration"
      ],
      "sections": [
        {
          "section_id": 1,
          "title": "What is Motion and Force?",
          "duration_minutes": 2,
          "concept": "Objects naturally resist changes to their motion (inertia); force makes things move, stop, or change direction.",
          "explanation_goal": "Establish the prerequisite idea that force causes a change in motion.",
          "example": "Think of a soccer ball: it stays still until you kick it, and it keeps rolling even after you stop kicking.",
          "visual_type": "Diagram showing a ball at rest and a foot applying force",
          "interaction": {
            "type": "question",
            "question": "Why does a soccer ball stay still until someone kicks it?",
            "expected_concept": "Inertia - an object at rest stays at rest without an external force"
          }
        },
        {
          "section_id": 2,
          "title": "Newton's First Law",
          "duration_minutes": 3,
          "concept": "Newton's First Law states objects continue in a state of rest or uniform motion unless acted upon by a net external force.",
          "explanation_goal": "Help the student connect the soccer ball example to the formal statement of the first law.",
          "example": "Sliding a book across a table: it moves then stops because friction (a force) slows it down.",
          "visual_type": "Animated diagram of a puck sliding on ice vs. rough surface",
          "interaction": {
            "type": "question",
            "question": "If a book slides across a table and stops, what is acting on the book?",
            "expected_concept": "Friction is a force that slows moving objects"
          }
        },
        {
          "section_id": 3,
          "title": "Newton's Second Law",
          "duration_minutes": 3,
          "concept": "Newton's Second Law describes how force, mass, and acceleration relate: force equals mass times acceleration.",
          "explanation_goal": "Introduce the relationship F=ma using a simple example with proportional reasoning.",
          "example": "Pushing an empty shopping cart is easy; pushing a full one takes more force to get the same acceleration.",
          "visual_type": "Comparison diagram of pushing light vs. heavy carts with arrows for force",
          "interaction": {
            "type": "question",
            "question": "Why is it harder to get a full shopping cart to move quickly compared to an empty one?",
            "expected_concept": "More mass requires more force for the same acceleration"
          }
        },
        {
          "section_id": 4,
          "title": "Newton's Third Law",
          "duration_minutes": 2,
          "concept": "Newton's Third Law states for every action there is an equal and opposite reaction.",
          "explanation_goal": "Help the student understand paired forces in everyday movements.",
          "example": "When you jump, you push down on the ground and the ground pushes you upward.",
          "visual_type": "Diagram of a swimmer pushing off the wall with opposite arrows",
          "interaction": {
            "type": "question",
            "question": "When you push a wall, does the wall push back? What does that mean?",
            "expected_concept": "Equal and opposite reaction forces"
          }
        }
      ]
    }"""
