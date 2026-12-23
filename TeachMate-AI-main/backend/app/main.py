from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import ALLOWED_ORIGINS, validate_llm_config
from .routes import health, lessons, documents, teaching
from .database import Base, engine
from .services.document_service import ensure_upload_dir
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)
ensure_upload_dir()

try:
    validate_llm_config()
    logger.info("LLM configuration validated at startup")
except ValueError as e:
    logger.warning(f"LLM configuration warning at startup: {e}")

app = FastAPI(title="AI Teacher API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(lessons.router, prefix="/api/lessons", tags=["lessons"])
app.include_router(documents.router, prefix="/api/documents", tags=["documents"])
app.include_router(teaching.router, prefix="/api/teaching", tags=["teaching"])

logger.info("AI Teacher backend started")
