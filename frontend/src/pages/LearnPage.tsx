import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, PartyPopper, RotateCcw, X } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { ApiError, coursesApi, errorMessage, teachingApi } from '../api';
import { Banner, ErrorState, Spinner } from '../components/Feedback';
import { FocusLayout } from '../components/FocusLayout';
import { Markdown } from '../components/Markdown';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useCourses } from '../lib/courses';
import { learnPath } from '../lib/format';
import type { Concept, Course, LessonStage, TeachingSession } from '../types';

const STAGE_LABEL: Record<LessonStage, string> = {
  motivate: 'Why it matters',
  establish: 'The core idea',
  connect: 'Connections',
  verify: 'Check yourself',
};
const STAGES: LessonStage[] = ['motivate', 'establish', 'connect', 'verify'];

// Remember the lesson for each concept during this browser session,
// so a refresh continues the same lesson instead of starting over.
const STORAGE_KEY = 'exampilot-lessons';
// Requests already running, so React's double effects never create two lessons.
const pending = new Map<string, Promise<TeachingSession>>();

function savedLessons(): Record<string, string> {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY) || '{}') as Record<string, string>;
  } catch {
    return {};
  }
}

function rememberLesson(key: string, sessionId: string | null) {
  const lessons = savedLessons();
  if (sessionId) lessons[key] = sessionId;
  else delete lessons[key];
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(lessons));
}

function openLesson(courseId: string, conceptId: string, fresh: boolean): Promise<TeachingSession> {
  const key = `${courseId}:${conceptId}`;
  const running = pending.get(key);
  if (running) return running;

  const request = (async () => {
    const savedId = fresh ? null : savedLessons()[key];
    if (savedId) {
      try {
        const saved = await teachingApi.get(savedId);
        // A finished lesson is not reopened: "Learn" always starts a new one.
        if (saved.status !== 'completed') return saved;
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
    }
    const session = await teachingApi.create(courseId, conceptId);
    rememberLesson(key, session.id);
    return session;
  })();

  pending.set(key, request);
  void request.finally(() => pending.delete(key)).catch(() => undefined);
  return request;
}

function findNextConcept(course: Course | null, conceptId: string): Concept | null {
  const all = (course?.knowledge_map.chapters ?? []).flatMap((chapter) => chapter.concepts ?? []);
  const index = all.findIndex((concept) => (concept.id ?? concept.name) === conceptId);
  const rest = [...all.slice(index + 1), ...all.slice(0, Math.max(0, index))];
  // Prefer the next concept that is not understood yet.
  return (
    rest.find((concept) => course?.mastery[concept.id ?? concept.name]?.status !== 'established') ?? rest[0] ?? null
  );
}

export function LearnPage() {
  // React Router already decodes URL parameters.
  const { id: courseId = '', concept: conceptId = '' } = useParams();
  useDocumentTitle(conceptId);
  const { refresh: refreshCourses } = useCourses();

  const [course, setCourse] = useState<Course | null>(null);
  const [session, setSession] = useState<TeachingSession | null>(null);
  const [viewStage, setViewStage] = useState<LessonStage | null>(null);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState<'' | 'advance' | 'answer' | 'finish'>('');
  const [reflection, setReflection] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    coursesApi.get(courseId).then((value) => active && setCourse(value)).catch(() => undefined);
    return () => {
      active = false;
    };
  }, [courseId]);

  useEffect(() => {
    let active = true;
    setSession(null);
    setLoadError('');
    setViewStage(null);
    openLesson(courseId, conceptId, attempt > 0)
      .then((value) => {
        if (!active) return;
        setSession(value);
        setReflection(value.reflection || '');
      })
      .catch((cause: unknown) => active && setLoadError(errorMessage(cause, 'Could not start the lesson.')));
    return () => {
      active = false;
    };
  }, [courseId, conceptId, attempt]);

  const advance = useCallback(async () => {
    if (!session) return;
    setBusy('advance');
    setError('');
    try {
      const next = await teachingApi.advance(session.id);
      setSession(next);
      setViewStage(null);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load the next part.'));
    } finally {
      setBusy('');
    }
  }, [session]);

  async function answer(choice: string) {
    if (!session || session.check_result) return;
    setBusy('answer');
    setError('');
    try {
      const response = await teachingApi.answer(session.id, choice);
      setSession({ ...session, check_result: response.check_result });
      void refreshCourses();
    } catch (cause) {
      setError(errorMessage(cause, 'Could not check your answer.'));
    } finally {
      setBusy('');
    }
  }

  async function finish() {
    if (!session) return;
    setBusy('finish');
    setError('');
    try {
      if (reflection.trim() && reflection.trim() !== session.reflection) {
        await teachingApi.reflect(session.id, reflection.trim());
      }
      const done = await teachingApi.advance(session.id);
      setSession(done);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (cause) {
      setError(errorMessage(cause, 'Could not finish the lesson.'));
    } finally {
      setBusy('');
    }
  }

  function restart() {
    rememberLesson(`${courseId}:${conceptId}`, null);
    setAttempt((value) => value + 1);
  }

  const exitTo = `/courses/${courseId}`;

  if (loadError) {
    return (
      <FocusLayout exitTo={exitTo} exitLabel="Back to course" title={conceptId}>
        <ErrorState title="Can’t start this lesson" message={loadError} onRetry={() => setAttempt((value) => value + 1)} />
      </FocusLayout>
    );
  }

  if (!session) {
    return (
      <FocusLayout exitTo={exitTo} exitLabel="Back to course" title={conceptId} subtitle={course?.title}>
        <div className="lesson">
          <LessonSkeleton />
        </div>
      </FocusLayout>
    );
  }

  const currentIndex = STAGES.indexOf(session.stage);
  const shownStage = viewStage ?? session.stage;
  const shownContent = session.history.find((item) => item.stage === shownStage)?.content ?? session.content;
  const reviewing = viewStage !== null && viewStage !== session.stage;
  const completed = session.status === 'completed';
  const nextConcept = findNextConcept(course, session.concept_id);

  const stepper = (
    <ol className="stepper" aria-label="Lesson steps">
      {STAGES.map((stage, index) => {
        const reached = index <= currentIndex || completed;
        const done = index < currentIndex || completed;
        return (
          <li key={stage} className={`${done ? 'done' : ''}${stage === shownStage && !completed ? ' current' : ''}`}>
            <button
              type="button"
              onClick={() => setViewStage(stage === session.stage ? null : stage)}
              disabled={!reached || completed || !!busy}
              aria-current={stage === shownStage ? 'step' : undefined}
            >
              <span className="stepper-dot">{done ? <Check size={12} /> : index + 1}</span>
              <span className="stepper-label">{STAGE_LABEL[stage]}</span>
            </button>
          </li>
        );
      })}
    </ol>
  );

  if (completed) {
    const result = session.check_result;
    return (
      <FocusLayout exitTo={exitTo} exitLabel="Back to course" title={session.concept_id} subtitle={course?.title} progress={stepper}>
        <div className="lesson lesson-complete">
          <span className="complete-icon">
            <PartyPopper size={28} />
          </span>
          <h1>Lesson complete</h1>
          <p className="lead">
            {result
              ? result.correct
                ? `You answered the check question correctly, so ${session.concept_id} is now marked as understood. A later mistake in a quiz will put it back on your review list.`
                : 'The check question was a miss. Reread “The core idea”, then try a knowledge check later.'
              : `You worked through ${session.concept_id}.`}
          </p>
          <div className="row-actions center">
            {nextConcept && (
              <Link to={learnPath(courseId, nextConcept.id ?? nextConcept.name)} className="button button-primary">
                Next: {nextConcept.name} <ArrowRight size={16} />
              </Link>
            )}
            <Link to={exitTo} className="button button-secondary">
              Back to course
            </Link>
            <button type="button" className="button button-ghost" onClick={restart}>
              <RotateCcw size={16} /> Start this lesson again
            </button>
          </div>
        </div>
      </FocusLayout>
    );
  }

  const question = session.check_question;
  const result = session.check_result;
  const showCheck = shownStage === 'verify' && !reviewing && question;

  return (
    <FocusLayout exitTo={exitTo} exitLabel="Back to course" title={session.concept_id} subtitle={course?.title} progress={stepper}>
      <article className="lesson">
        <p className="lesson-stage">
          Step {STAGES.indexOf(shownStage) + 1} of 4 · {STAGE_LABEL[shownStage]}
        </p>
        <h1 className="lesson-title">{session.concept_id}</h1>

        {busy === 'advance' ? <LessonSkeleton /> : <Markdown>{shownContent}</Markdown>}

        {session.sources.length > 0 && shownStage === 'establish' && busy !== 'advance' && (
          <p className="lesson-sources">From your course: {session.sources.map((s) => `${s.document_name} p.${s.page}`).join(', ')}</p>
        )}

        {showCheck && busy !== 'advance' && (
          <section className="check" aria-labelledby="check-heading">
            <h2 id="check-heading">{question.question}</h2>
            <div className="options">
              {Object.entries(question.options).map(([key, text]) => {
                let state = '';
                if (result) {
                  if (key === result.correct_answer) state = ' right';
                  else if (key === result.answer) state = ' wrong';
                  else state = ' faded';
                }
                return (
                  <button
                    key={key}
                    type="button"
                    className={`option${state}`}
                    onClick={() => void answer(key)}
                    disabled={!!result || !!busy}
                    aria-pressed={result?.answer === key}
                  >
                    <span className="option-key">{key}</span>
                    <span className="option-text">{text}</span>
                    {result && key === result.correct_answer && <Check size={18} className="option-check" aria-hidden="true" />}
                    {result && key === result.answer && !result.correct && <X size={18} className="option-check" aria-hidden="true" />}
                  </button>
                );
              })}
            </div>
            {busy === 'answer' && <p className="muted">Checking…</p>}
            {result && (
              <div className={`check-feedback ${result.correct ? 'good' : 'bad'}`} role="status">
                <strong>{result.correct ? 'Correct. This concept is now marked as understood. +50 points!' : `Not quite. The answer is ${result.correct_answer}.`}</strong>
                {result.explanation && <p>{result.explanation}</p>}
              </div>
            )}
          </section>
        )}

        {shownStage === 'verify' && !reviewing && result && (
          <div className="field reflection">
            <label htmlFor="reflection">In your own words, what is {session.concept_id}?</label>
            <textarea
              id="reflection"
              className="input"
              rows={3}
              value={reflection}
              onChange={(event) => setReflection(event.target.value)}
              placeholder="Optional. Explaining it helps you remember it."
              maxLength={4000}
            />
          </div>
        )}

        {error && <Banner tone="error">{error}</Banner>}

        <div className="lesson-actions">
          {reviewing ? (
            <button type="button" className="button button-primary" onClick={() => setViewStage(null)}>
              Back to {STAGE_LABEL[session.stage].toLowerCase()} <ArrowRight size={16} />
            </button>
          ) : session.stage !== 'verify' ? (
            <>
              {currentIndex > 0 && (
                <button type="button" className="button button-ghost" onClick={() => setViewStage(STAGES[currentIndex - 1])} disabled={!!busy}>
                  <ArrowLeft size={16} /> Previous step
                </button>
              )}
              <button type="button" className="button button-primary" onClick={() => void advance()} disabled={!!busy}>
                {busy === 'advance' ? <Spinner size={16} /> : null}
                {busy === 'advance' ? 'Writing the next step…' : `Continue to ${STAGE_LABEL[STAGES[currentIndex + 1]].toLowerCase()}`}
                {busy !== 'advance' && <ArrowRight size={16} />}
              </button>
            </>
          ) : (
            <button type="button" className="button button-primary" onClick={() => void finish()} disabled={!!busy || (!!question && !result)}>
              {busy === 'finish' && <Spinner size={16} />}
              Finish lesson
            </button>
          )}
        </div>
        {session.stage === 'verify' && question && !result && !reviewing && <p className="muted lesson-hint">Answer the question to finish the lesson.</p>}
      </article>
    </FocusLayout>
  );
}

function LessonSkeleton() {
  return (
    <div className="skeleton" role="status" aria-live="polite">
      <span className="visually-hidden">Writing your lesson…</span>
      <p className="skeleton-caption">
        <Spinner size={16} /> Writing your lesson from the course material…
      </p>
      <div className="skeleton-line" style={{ width: '92%' }} />
      <div className="skeleton-line" style={{ width: '100%' }} />
      <div className="skeleton-line" style={{ width: '78%' }} />
      <div className="skeleton-line" style={{ width: '86%' }} />
      <div className="skeleton-line" style={{ width: '60%' }} />
    </div>
  );
}
