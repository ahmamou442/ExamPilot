# Architecture

```text
Browser (React)  ──/api──▶  Vite dev proxy  ──▶  FastAPI routes  ──▶  services  ──▶  agents (AI) / rag (search) / SQLite
```

- **Routes** (`app/api/routes`) only handle HTTP: validation, status codes, response shape.
- **Services** (`app/services`) hold the app logic: processing uploads, building quizzes,
  grading, lessons, mastery, study plans.
- **Agents** (`app/agents`) are the three AI roles: Course Analyst (knowledge map),
  Tutor (questions and lessons) and Study Coach (study plan). They are built with the
  **OpenAI Agents SDK**: `runner.py` makes each one an SDK `Agent` (instructions + a
  Pydantic output type) and runs it with `Runner.run`; an answer that does not match
  the type is asked for once more. The Tutor also gets a function tool,
  `search_course` (`tools.py`), which it calls by itself to look up more passages in
  the course's FAISS index (for example a prerequisite). With OpenAI every run is
  traced in the OpenAI dashboard (Logs › Traces); Groq runs through the SDK's Chat
  Completions model.
  With no API key it returns `None` and every agent uses an offline fallback built
  from the course text (demo mode).
- **AI output is checked, never trusted**: questions must have 3-4 distinct options and
  a correct answer that exists; letters like "Option B" are normalised; concept names
  are matched to real concepts in the map; broken questions are dropped.
- **RAG** (`app/rag`): PDF text → cleaned → chunked per page → FAISS index per course.
  The embedding method is stored next to the index, so adding an OpenAI key later
  rebuilds old indexes automatically instead of crashing.
- **Grading is deterministic** and happens on the server. Correct answers are removed
  from every response until the student has answered.
- **Mastery**: every answer is evidence (right/wrong) for one concept. The last 6
  answers decide the status: understood (≥ 75% and at least 2 answers), shaky (≥ 50%),
  needs work (< 50%), not started.

## Storage

`DATA_DIR` (default `backend/data`):

- `app.db` – SQLite: courses, documents, diagnostics, exams, lessons, study plans, mastery.
- `courses/<id>/documents` – the uploaded PDFs.
- `courses/<id>/extracted` – page text per PDF.
- `courses/<id>/vectors` – FAISS index, chunks and embedding info.
