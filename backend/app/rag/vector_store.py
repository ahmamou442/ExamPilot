import json
from pathlib import Path

import faiss
import numpy as np

from app.core.errors import CourseGoneError
from app.rag.embeddings import EMBEDDING_BACKEND, embed_texts


class CourseVectorStore:
    """One FAISS index per course, saved next to the chunks it was built from."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.index_path = folder / "index.faiss"
        self.chunks_path = folder / "chunks.json"
        self.meta_path = folder / "meta.json"
        self.index = None
        self.chunks = []

    def build(self, chunks):
        self.folder.mkdir(parents=True, exist_ok=True)
        vectors = np.ascontiguousarray(embed_texts([chunk["text"] for chunk in chunks]), dtype="float32")
        faiss.normalize_L2(vectors)
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.chunks = chunks
        faiss.write_index(self.index, str(self.index_path))
        self.chunks_path.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
        self.meta_path.write_text(json.dumps({"backend": EMBEDDING_BACKEND}), encoding="utf-8")

    def load(self):
        if not self.chunks_path.exists():
            raise CourseGoneError("The files of this course are missing. Delete it and upload the PDFs again.")
        self.chunks = json.loads(self.chunks_path.read_text(encoding="utf-8"))

        meta = {}
        if self.meta_path.exists():
            meta = json.loads(self.meta_path.read_text(encoding="utf-8"))

        # Rebuild if the index is missing or was made with a different embedding method.
        if not self.index_path.exists() or meta.get("backend") != EMBEDDING_BACKEND:
            self.build(self.chunks)
        else:
            self.index = faiss.read_index(str(self.index_path))

    def search_many(self, queries, k=5):
        """Return the k best chunks for every query (one list per query)."""
        if self.index is None:
            self.load()
        if not queries or not self.chunks:
            return [[] for _ in queries]

        vectors = np.ascontiguousarray(embed_texts(queries), dtype="float32")
        faiss.normalize_L2(vectors)
        scores, indexes = self.index.search(vectors, min(k, len(self.chunks)))

        results = []
        for row_scores, row_indexes in zip(scores, indexes):
            results.append([
                {**self.chunks[int(i)], "score": float(score)}
                for score, i in zip(row_scores, row_indexes)
                if i >= 0
            ])
        return results

    def search(self, query, k=5):
        return self.search_many([query], k)[0]
