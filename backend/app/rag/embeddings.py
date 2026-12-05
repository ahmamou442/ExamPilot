import hashlib
import re

import numpy as np

from app.core.config import API_KEY, EMBED_MODEL
from app.core.errors import AIServiceError

BATCH_SIZE = 64

# Name of the embedding method in use. Stored next to each index so an index
# built with another method (e.g. before an API key was added) gets rebuilt.
EMBEDDING_BACKEND = f"openai:{EMBED_MODEL}" if API_KEY else "local-hash-384"


def local_embed(text, dim=384):
    """Lightweight deterministic embedding for demo mode (keyword based, not semantic)."""
    vec = np.zeros(dim, dtype="float32")
    for token in re.findall(r"[^\W_]+", text.lower()):
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        number = int.from_bytes(digest, "little")
        vec[number % dim] += 1 if (number >> 8) & 1 else -1
    norm = np.linalg.norm(vec)
    return vec / norm if norm else vec


def embed_texts(texts):
    if not texts:
        return np.zeros((0, 384), dtype="float32")

    if not API_KEY:
        return np.asarray([local_embed(text) for text in texts], dtype="float32")

    from openai import OpenAI, OpenAIError

    client = OpenAI(api_key=API_KEY, timeout=60)
    vectors = []
    try:
        for start in range(0, len(texts), BATCH_SIZE):
            batch = [text[:8000] or " " for text in texts[start:start + BATCH_SIZE]]
            response = client.embeddings.create(model=EMBED_MODEL, input=batch)
            vectors.extend(item.embedding for item in response.data)
    except OpenAIError as exc:
        raise AIServiceError("Could not create embeddings with OpenAI. Check OPENAI_API_KEY in backend/.env.") from exc
    return np.asarray(vectors, dtype="float32")


def embed_query(text):
    return embed_texts([text])[0]
