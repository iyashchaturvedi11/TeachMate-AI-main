import os
from pathlib import Path
from dotenv import load_dotenv

# Anchor the .env lookup to the project root (this file: backend/app/config.py
# -> up two levels) and override existing environment variables so the real key
# always wins. Otherwise load_dotenv() only walks up from the process CWD and,
# by default, never overrides OS environment values that may shadow the .env
# with a stale/placeholder secret.
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
if _ENV_FILE.exists():
    load_dotenv(_ENV_FILE, override=True)
else:
    load_dotenv(override=True)

LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")

DID_API_KEY = os.getenv("DID_API_KEY")
# Optional flags that keep .env backward compatible (all absent -> auto-detect
# from the presence of a real DID_API_KEY). DID_ENABLED=false always disables the
# avatar provider (frontend falls back to browser TTS). DID_MODE can be
# "talks" (default, generated talking-head video) — streams/clips are not used.
DID_ENABLED = os.getenv("DID_ENABLED", "true").strip().lower() in ("1", "true", "yes", "on")
DID_MODE = os.getenv("DID_MODE", "talks").strip().lower()

BACKEND_HOST = os.getenv("BACKEND_HOST", "0.0.0.0")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./teachmate.db")

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

PLACEHOLDER_API_KEYS = {
    "your_api_key_here",
    "your_openrouter_key",
    "your_openrouter_api_key_here",
    "your_did_key",
    "your_did_api_key_here",
    "replace_me",
    "sk-placeholder",
}


def validate_llm_config() -> None:
    """Raise a clear configuration error if the LLM cannot be used as configured.

    A missing or placeholder API key / model indicates the backend is not yet
    configured, so we fail loudly instead of silently picking an arbitrary model.
    """
    if not LLM_MODEL:
        raise ValueError(
            "LLM_MODEL is not set. Add a model (e.g. a free OpenRouter model) to the "
            "backend .env file and restart the backend."
        )
    if not LLM_API_KEY:
        raise ValueError(
            "LLM_API_KEY is not set. Add the OpenRouter API key to the backend .env "
            "file and restart the backend."
        )
    if LLM_API_KEY.strip().lower() in PLACEHOLDER_API_KEYS:
        raise ValueError(
            "LLM_API_KEY is a placeholder. Set the real OpenRouter API key in the "
            "backend .env file and restart the backend."
        )
