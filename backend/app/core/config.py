"""Application settings, read once from environment variables (and backend/.env)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

# Load backend/.env no matter which folder uvicorn was started from.
load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
if not DATA_DIR.is_absolute():
    DATA_DIR = (BASE_DIR / DATA_DIR).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)

# OpenAI is used for embeddings when a key is present (and for chat if chosen).
API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
EMBED_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

# Chat model provider: "groq" or "openai".
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
# Prefer OpenAI when its key is available. Groq remains an optional provider,
# and LLM_PROVIDER can explicitly select either provider.
DEFAULT_PROVIDER = "openai" if API_KEY else ("groq" if GROQ_API_KEY else "openai")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower()

if LLM_PROVIDER == "groq":
    LLM_API_KEY = GROQ_API_KEY
    MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    LLM_BASE_URL = "https://api.groq.com/openai/v1"
elif LLM_PROVIDER == "openai":
    LLM_API_KEY = API_KEY
    MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    LLM_BASE_URL = None
else:
    raise ValueError(f"Unsupported LLM_PROVIDER '{LLM_PROVIDER}'. Use 'groq' or 'openai'.")

AI_ENABLED = bool(LLM_API_KEY)
DEMO_MODE = not AI_ENABLED

# Seconds to wait for one AI answer before giving up.
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "90"))

# How many characters of course text one AI request may contain.
# The default fits Groq's free tier (about 8k tokens per minute).
ANALYSIS_CONTEXT_CHARS = int(os.getenv("ANALYSIS_CONTEXT_CHARS", "16000"))
QUESTION_CONTEXT_CHARS = int(os.getenv("QUESTION_CONTEXT_CHARS", "10000"))

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "30"))

# Browser origins allowed to call the API directly (comma separated).
# In development the Vite proxy is used, so CORS is only a fallback.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    ).split(",")
    if origin.strip()
]
