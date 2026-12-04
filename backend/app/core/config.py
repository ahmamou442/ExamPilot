# import os
# from pathlib import Path
# from dotenv import load_dotenv
# load_dotenv()
# BASE_DIR=Path(__file__).resolve().parents[2]
# DATA_DIR=Path(os.getenv("DATA_DIR", str(BASE_DIR / "data"))).resolve()
# API_KEY=os.getenv("OPENAI_API_KEY", "").strip()
# MODEL=os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
# EMBED_MODEL=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
# MAX_UPLOAD_MB=int(os.getenv("MAX_UPLOAD_MB", "30"))
# DEMO_MODE=not bool(API_KEY)
# DATA_DIR.mkdir(parents=True, exist_ok=True)

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data"))).resolve()

# OpenAI is kept separately for embeddings.
API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
EMBED_MODEL = os.getenv(
    "OPENAI_EMBEDDING_MODEL",
    "text-embedding-3-small"
)

# Select the LLM provider.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
LLM_PROVIDER = os.getenv(
    "LLM_PROVIDER",
    "groq" if GROQ_API_KEY else "openai"
).strip().lower()

if LLM_PROVIDER == "groq":
    LLM_API_KEY = GROQ_API_KEY
    MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    LLM_BASE_URL = "https://api.groq.com/openai/v1"
elif LLM_PROVIDER == "openai":
    LLM_API_KEY = API_KEY
    MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    LLM_BASE_URL = None
else:
    raise ValueError(f"Unsupported LLM provider: {LLM_PROVIDER}")

AI_ENABLED = bool(LLM_API_KEY)
DEMO_MODE = not AI_ENABLED

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "30"))

DATA_DIR.mkdir(parents=True, exist_ok=True)
