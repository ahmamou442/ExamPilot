# ExamPilot

**Turn your course PDFs into a map of what to learn, find your gaps, and close them.**

ExamPilot reads the PDFs from a class, builds a knowledge map of its chapters and
concepts, quizzes you to find what you don't know yet, and teaches those concepts
with short guided lessons. Every answer updates your progress, so the app always
knows what you should study next.

## What you can do

| Feature | What it does |
|---|---|
| **Add a course** | Drag and drop up to 10 PDFs. Text is extracted (scanned pages use OCR when Tesseract is installed). |
| **Knowledge map** | Chapters and concepts with definitions, goals, prerequisites and common mistakes. Search and filter by status. |
| **Knowledge check** | A short quiz across the whole course. Each answer is saved as you go. |
| **Practice exam** | 5, 8 or 12 questions that focus on your weak concepts, graded at the end, with a full answer review. |
| **Guided lessons** | Four steps per concept: why it matters → the core idea → connections → check yourself (graded question). |
| **Progress** | Every concept is *Understood*, *Shaky*, *Needs work* or *Not started*, based on your recent answers. |
| **Study plan** | A short, prioritised to-do list built from your results. |
| **Study next** | The home page suggests the concepts that need the most work, across all courses. |
| **Rewards** | Points, levels, a daily streak and six badges, so students want to come back. |

Also: light and dark theme, keyboard shortcuts in quizzes (A–D or 1–4, Enter, arrows),
and works on phones.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, lucide icons, react-markdown |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy (SQLite) |
| AI | **OpenAI Agents SDK** (3 agents, a `search_course` tool, tracing) on **OpenAI**, or Groq |
| Search | FAISS with OpenAI embeddings, or a local keyword embedding without a key |
| PDF | PyMuPDF, optional Tesseract OCR |

```text
ExamPilot/
├── backend/
│   ├── app/
│   │   ├── agents/     Agents SDK agents (analyst, tutor, coach), tools and prompts
│   │   ├── api/        HTTP routes
│   │   ├── core/       settings and errors
│   │   ├── db/         database setup
│   │   ├── models/     database tables
│   │   ├── rag/        PDF reading, chunking, search
│   │   ├── schemas/    shapes of AI answers
│   │   └── services/   app logic (courses, quizzes, lessons, progress)
│   ├── scripts/check_ai.py   checks your AI key with every agent
│   └── tests/
├── frontend/
│   └── src/
│       ├── components/  layout and shared UI
│       ├── hooks/       small React hooks
│       ├── lib/         shared state and helpers
│       └── pages/       one file per screen
└── docs/
```

## Setup (Windows / PowerShell)

You need **Python 3.11+**, **Node.js 20.19+** and **Git**.

### 1. Backend

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

If PowerShell blocks the activation script, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and try again.

### 2. OpenAI API key (optional, recommended)

Create an API key in the [OpenAI API keys page](https://platform.openai.com/api-keys).
Open `backend\.env` and add or replace this setting (if that file does not exist yet,
copy `backend\.env.example` first):

```env
OPENAI_API_KEY=your-key-here
LLM_PROVIDER=openai
```

Restart the backend after saving the file. ExamPilot will use OpenAI for course
analysis, quizzes, lessons, study plans, and semantic search. The default chat model
is `gpt-4.1-mini`; change `OPENAI_MODEL` in `backend/.env` if needed.

API usage and billing are separate from ChatGPT. Confirm your $50 balance appears
under the API organization you use for this key in the [API billing settings](https://platform.openai.com/settings/organization/billing/overview).
The app never sends your key to the browser; keep it in `backend/.env` and do not commit it.

Without a key ExamPilot runs in **demo mode**: the knowledge map comes from your
PDF's headings and quizzes use the definitions from your course. To use Groq instead,
set `GROQ_API_KEY` and `LLM_PROVIDER=groq`. Check that your key works with:

```powershell
cd backend
python -m scripts.check_ai
```

### 3. Frontend

```powershell
cd frontend
npm install
```

## Run

Use two terminals.

**Terminal 1, backend:**

```powershell
cd backend
..\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
```

**Terminal 2, frontend:**

```powershell
cd frontend
npm run dev
```

Open **http://localhost:5173**. The frontend forwards `/api` requests to the backend
on port 8000 (see `frontend/vite.config.ts`), so no CORS setup is needed.

API docs: http://127.0.0.1:8000/docs

### With Docker

```powershell
docker compose up --build
```

## Tests

```powershell
.\.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\python -m pytest backend\tests
cd frontend; npm run build
```

The backend tests run offline, without an AI key: they upload a generated PDF and go
through the knowledge check, practice exam, lesson, study plan and delete.

## Settings (`backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | | Use Groq for AI |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Groq model |
| `OPENAI_API_KEY` | | Use OpenAI for AI and embeddings |
| `OPENAI_MODEL` | `gpt-4.1-mini` | OpenAI chat model |
| `LLM_PROVIDER` | OpenAI if its key is set; otherwise Groq if its key is set | `groq` or `openai` |
| `ANALYSIS_CONTEXT_CHARS` | `16000` | Course text per analysis request (lower it if the AI says "too large") |
| `QUESTION_CONTEXT_CHARS` | `10000` | Course text per quiz or lesson request |
| `LLM_TIMEOUT` | `90` | Seconds to wait for the AI |
| `MAX_UPLOAD_MB` | `30` | Maximum size per PDF |
| `DATA_DIR` | `./data` | Where the database and course files are stored |

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Server status and AI mode |
| GET | `/api/dashboard` | Progress across courses and "study next" |
| POST | `/api/courses/upload` | Upload PDFs (multipart: `files`, optional `title`) |
| GET | `/api/courses` | List courses with progress |
| GET | `/api/courses/{id}` | Course, knowledge map, progress, files, quiz history, study plan |
| DELETE | `/api/courses/{id}` | Delete a course and all its data |
| GET / POST | `/api/courses/{id}/study-plan` | Latest study plan / make a new one |
| POST | `/api/courses/{id}/diagnostic` | Start a knowledge check |
| GET | `/api/diagnostics/{id}` | Questions, saved answers, results when finished |
| POST | `/api/diagnostics/{id}/answer` | Save one answer |
| POST | `/api/exams/course/{id}` | Create a practice exam (`{"count": 8}`) |
| GET | `/api/exams/{id}` | Exam questions, results when submitted |
| POST | `/api/exams/{id}/submit` | Submit all answers |
| POST | `/api/teaching-sessions` | Start a lesson (`course_id`, `concept_id`) |
| GET | `/api/teaching-sessions/{id}` | Lesson state |
| POST | `/api/teaching-sessions/{id}/advance` | Go to the next step |
| POST | `/api/teaching-sessions/{id}/check` | Answer the check question (`choice`) or save a `reflection` |

Correct answers never reach the browser before you answer.

## Troubleshooting

- **"Can't reach the ExamPilot server"**: the backend is not running. Start it (Terminal 1).
- **`ModuleNotFoundError`**: activate the virtual environment, and run uvicorn from the `backend` folder.
- **"looks like a scanned PDF"**: install [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) or upload a PDF whose text can be selected.
- **"rate limit" or "too large"**: Groq's free tier allows a limited number of tokens per minute. Wait a minute, or lower `ANALYSIS_CONTEXT_CHARS`.
- **Every request fails with `get_logger()` in the backend log**: an incompatible `opentelemetry-api` was installed. Run `pip install -r backend\requirements.txt` again (it pins a working version).
