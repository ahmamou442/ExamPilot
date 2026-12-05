import type {
  Assessment,
  CheckResult,
  Course,
  CourseSummary,
  Dashboard,
  Health,
  QuizResult,
  Rewards,
  StudyPlan,
  TeachingSession,
} from './types';

// "/api" goes through the Vite proxy in development (see vite.config.ts).
const BASE_URL = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '');

/** An error with the HTTP status, so pages can react to 404 and similar. */
export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function readErrorDetail(body: unknown): string | null {
  if (typeof body !== 'object' || body === null || !('detail' in body)) return null;
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === 'string') return detail;
  // FastAPI validation errors are a list of { msg, loc }.
  if (Array.isArray(detail)) {
    return detail
      .map((item) => (typeof item === 'object' && item && 'msg' in item ? String(item.msg) : String(item)))
      .join(' ');
  }
  return null;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path.startsWith('/') ? path : `/${path}`}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError('Can’t reach the ExamPilot server. Start the backend, then try again.', 0);
  }

  if (!response.ok) {
    let message =
      response.status === 502 || response.status === 504
        ? 'Can’t reach the ExamPilot server. Start the backend, then try again.'
        : `Request failed (${response.status}).`;
    try {
      message = readErrorDetail(await response.json()) ?? message;
    } catch {
      // The body was not JSON; keep the default message.
    }
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return api<T>(path, {
    method: 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

const id = encodeURIComponent;

export function errorMessage(error: unknown, fallback = 'Something went wrong. Try again.'): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export const systemApi = {
  health: () => api<Health>('/health'),
  dashboard: () => api<Dashboard>('/dashboard'),
  rewards: () => api<Rewards>('/rewards'),
};

export const coursesApi = {
  list: () => api<CourseSummary[]>('/courses'),
  get: (courseId: string) => api<Course>(`/courses/${id(courseId)}`),
  upload: (form: FormData) => api<Course>('/courses/upload', { method: 'POST', body: form }),
  remove: (courseId: string) => api<{ deleted: boolean }>(`/courses/${id(courseId)}`, { method: 'DELETE' }),
  createStudyPlan: (courseId: string) => post<StudyPlan>(`/courses/${id(courseId)}/study-plan`),
};

export const assessmentApi = {
  startDiagnostic: (courseId: string) => post<Assessment>(`/courses/${id(courseId)}/diagnostic`),
  getDiagnostic: (diagnosticId: string) => api<Assessment>(`/diagnostics/${id(diagnosticId)}`),
  answerDiagnostic: (diagnosticId: string, questionId: string, answer: string) =>
    post<{ saved: boolean; completed: boolean; results: QuizResult | null }>(
      `/diagnostics/${id(diagnosticId)}/answer`,
      { question_id: questionId, answer },
    ),
  createExam: (courseId: string, count = 8) => post<Assessment>(`/exams/course/${id(courseId)}`, { count }),
  getExam: (examId: string) => api<Assessment>(`/exams/${id(examId)}`),
  submitExam: (examId: string, answers: Record<string, string>) =>
    post<QuizResult>(`/exams/${id(examId)}/submit`, { answers }),
};

export const teachingApi = {
  create: (courseId: string, conceptId: string) =>
    post<TeachingSession>('/teaching-sessions', { course_id: courseId, concept_id: conceptId }),
  get: (sessionId: string) => api<TeachingSession>(`/teaching-sessions/${id(sessionId)}`),
  advance: (sessionId: string) => post<TeachingSession>(`/teaching-sessions/${id(sessionId)}/advance`),
  answer: (sessionId: string, choice: string) =>
    post<{ check_result: CheckResult }>(`/teaching-sessions/${id(sessionId)}/check`, { choice }),
  reflect: (sessionId: string, reflection: string) =>
    post<{ reflection_saved: boolean }>(`/teaching-sessions/${id(sessionId)}/check`, { reflection }),
};
