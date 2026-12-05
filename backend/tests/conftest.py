import os
import sys
import tempfile
from pathlib import Path

# Run the tests offline in demo mode, with a throwaway data folder.
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="exampilot-test-")
os.environ["GROQ_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "openai"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
