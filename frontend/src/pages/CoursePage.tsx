import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ClipboardList,
  FileText,
  ListChecks,
  RotateCw,
  Search,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { assessmentApi, coursesApi, errorMessage } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { Banner, EmptyState, ErrorState, LoadingState, Spinner } from '../components/Feedback';
import { MasteryBar, MasteryLegend, StatusBadge, understoodPercent } from '../components/Mastery';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useResource } from '../hooks/useResource';
import { useCourses } from '../lib/courses';
import { formatDate, learnPath, plural, STATUS_LABEL } from '../lib/format';
import type { Concept, Course, MasteryStatus, StudyPlan } from '../types';

type Filter = 'all' | 'todo' | MasteryStatus;

const FILTERS: Array<{ value: Filter; label: string }> = [
  { value: 'all', label: 'All' },
  { value: 'todo', label: 'To review' },
  { value: 'not_assessed', label: STATUS_LABEL.not_assessed },
  { value: 'established', label: STATUS_LABEL.established },
];

const EXAM_SIZES = [5, 8, 12];

function conceptKey(concept: Concept) {
  return concept.id ?? concept.name;
}

export function CoursePage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const { refresh: refreshCourses } = useCourses();
  const { data: course, setData, error, status, loading, reload } = useResource(`course-${id}`, () => coursesApi.get(id));
  useDocumentTitle(course?.title);

  const [busy, setBusy] = useState<'' | 'diagnostic' | 'exam'>('');
  const [examSize, setExamSize] = useState(8);
  const [actionError, setActionError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  // Writing a quiz can take a while; don't jump to it if the user already left.
  const onPage = useRef(true);
  useEffect(() => {
    onPage.current = true;
    return () => {
      onPage.current = false;
    };
  }, []);

  async function startDiagnostic() {
    setBusy('diagnostic');
    setActionError('');
    try {
      const check = await assessmentApi.startDiagnostic(id);
      if (onPage.current) navigate(`/diagnostic/${check.id}`);
    } catch (cause) {
      setActionError(errorMessage(cause, 'Could not start the knowledge check.'));
      setBusy('');
    }
  }

  async function startExam() {
    setBusy('exam');
    setActionError('');
    try {
      const exam = await assessmentApi.createExam(id, examSize);
      if (onPage.current) navigate(`/exam/${exam.id}`);
    } catch (cause) {
      setActionError(errorMessage(cause, 'Could not create the practice exam.'));
      setBusy('');
    }
  }

  async function deleteCourse() {
    setDeleting(true);
    try {
      await coursesApi.remove(id);
      await refreshCourses();
      navigate('/', { replace: true });
    } catch (cause) {
      setActionError(errorMessage(cause, 'Could not delete the course.'));
      setConfirmDelete(false);
      setDeleting(false);
    }
  }

  if (loading && !course) return <LoadingState label="Loading course…" />;
  if (error || !course) {
    return (
      <ErrorState
        title={status === 404 ? 'Course not found' : 'Can’t open this course'}
        message={status === 404 ? 'It may have been deleted.' : error}
        onRetry={status === 404 ? undefined : reload}
      >
        <Link to="/" className="button button-ghost">
          Back to home
        </Link>
      </ErrorState>
    );
  }

  const ready = course.status === 'ready';
  const pages = course.documents.reduce((sum, doc) => sum + doc.pages, 0);

  return (
    <>
      <Link to="/" className="back-link">
        <ArrowLeft size={16} /> Home
      </Link>

      <header className="course-header">
        <div className="course-header-text">
          <h1>{course.title}</h1>
          {course.description && <p className="lead">{course.description}</p>}
          <p className="course-meta">
            {plural(course.documents.length, 'PDF')}, {plural(pages, 'page')} · {plural(course.concepts_count, 'concept')} · added{' '}
            {formatDate(course.created_at).toLowerCase()}
          </p>
        </div>
        <button type="button" className="icon-button" aria-label="Delete course" title="Delete course" onClick={() => setConfirmDelete(true)}>
          <Trash2 size={18} />
        </button>
      </header>

      {!ready ? (
        <ErrorState
          title={course.status === 'failed' ? 'This course could not be processed' : 'This course is still processing'}
          message={
            course.status === 'failed'
              ? 'Processing stopped before it finished (for example the server restarted). Delete it and upload the PDFs again.'
              : 'Refresh in a moment.'
          }
          onRetry={course.status === 'failed' ? undefined : reload}
        >
          {course.status === 'failed' && (
            <button type="button" className="button button-danger" onClick={() => setConfirmDelete(true)}>
              <Trash2 size={16} /> Delete course
            </button>
          )}
        </ErrorState>
      ) : (
        <>
          <section className="action-panel" aria-label="Test yourself">
            <div className="action-card action-card-primary">
              <div>
                <h2>Check what you know</h2>
                <p>A short quiz across the whole course. Your answers show which concepts to study.</p>
              </div>
              <button type="button" className="button button-primary" onClick={() => void startDiagnostic()} disabled={!!busy}>
                {busy === 'diagnostic' ? <Spinner size={16} /> : <ListChecks size={18} />}
                {busy === 'diagnostic' ? 'Writing questions…' : 'Start knowledge check'}
              </button>
            </div>
            <div className="action-card">
              <div>
                <h2>Practice exam</h2>
                <p>Mixed questions that focus on your weak spots. Graded at the end.</p>
              </div>
              <div className="exam-start">
                <div className="segmented" role="radiogroup" aria-label="Number of questions">
                  {EXAM_SIZES.map((size) => (
                    <button
                      key={size}
                      type="button"
                      role="radio"
                      aria-checked={examSize === size}
                      className={examSize === size ? 'selected' : ''}
                      onClick={() => setExamSize(size)}
                      disabled={!!busy}
                    >
                      {size}
                    </button>
                  ))}
                </div>
                <button type="button" className="button button-secondary" onClick={() => void startExam()} disabled={!!busy}>
                  {busy === 'exam' ? <Spinner size={16} /> : <ClipboardList size={18} />}
                  {busy === 'exam' ? 'Writing exam…' : `Start ${examSize}-question exam`}
                </button>
              </div>
            </div>
          </section>

          {busy && <p className="muted busy-note">The AI is writing questions from your course. This can take up to a minute.</p>}
          {actionError && <Banner tone="error">{actionError}</Banner>}

          <div className="course-layout">
            <KnowledgeMap course={course} />
            <aside className="course-side">
              <ProgressCard course={course} />
              <StudyPlanCard course={course} onPlan={(plan) => setData({ ...course, study_plan: plan })} />
              <HistoryCard course={course} />
              <DocumentsCard course={course} />
            </aside>
          </div>
        </>
      )}

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this course?"
        confirmLabel="Delete course"
        danger
        busy={deleting}
        onConfirm={() => void deleteCourse()}
        onCancel={() => setConfirmDelete(false)}
      >
        <p>“{course.title}” will be removed with its PDFs, quiz results and progress. This can’t be undone.</p>
      </ConfirmDialog>
    </>
  );
}

/* ------------------------------------------------------------------------ */

function KnowledgeMap({ course }: { course: Course }) {
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<Filter>('all');
  const [closed, setClosed] = useState<Set<number>>(new Set());
  const chapters = course.knowledge_map.chapters ?? [];

  const statusOf = (concept: Concept): MasteryStatus => course.mastery[conceptKey(concept)]?.status ?? 'not_assessed';

  const visible = useMemo(() => {
    const text = query.trim().toLowerCase();
    return chapters.map((chapter) => ({
      ...chapter,
      concepts: (chapter.concepts ?? []).filter((concept) => {
        const status = statusOf(concept);
        if (filter === 'todo' && !(status === 'misconception' || status === 'uncertain')) return false;
        if (filter !== 'all' && filter !== 'todo' && status !== filter) return false;
        if (!text) return true;
        return `${concept.name} ${concept.definition ?? ''}`.toLowerCase().includes(text);
      }),
    }));
  }, [chapters, query, filter, course.mastery]);

  const shown = visible.reduce((sum, chapter) => sum + chapter.concepts.length, 0);
  const filtering = query.trim() !== '' || filter !== 'all';

  function toggle(index: number) {
    setClosed((current) => {
      const next = new Set(current);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  }

  return (
    <section className="knowledge-map" aria-labelledby="map-heading">
      <div className="section-header">
        <h2 id="map-heading">Knowledge map</h2>
        <span className="muted">{plural(chapters.length, 'chapter')}</span>
      </div>

      {chapters.length > 0 && (
        <div className="map-toolbar">
          <label className="search">
            <Search size={16} aria-hidden="true" />
            <span className="visually-hidden">Search concepts</span>
            <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search concepts" />
            {query && (
              <button type="button" className="icon-button icon-button-sm" aria-label="Clear search" onClick={() => setQuery('')}>
                <X size={14} />
              </button>
            )}
          </label>
          <div className="chips" role="radiogroup" aria-label="Filter concepts">
            {FILTERS.map((item) => (
              <button
                key={item.value}
                type="button"
                role="radio"
                aria-checked={filter === item.value}
                className={`chip${filter === item.value ? ' selected' : ''}`}
                onClick={() => setFilter(item.value)}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {chapters.length === 0 ? (
        <EmptyState title="No concepts found">The analysis didn’t find clear concepts in these PDFs. Try uploading clearer text-based files.</EmptyState>
      ) : shown === 0 ? (
        <EmptyState title="Nothing matches">
          {filter === 'todo' ? 'No concepts to review right now. ' : ''}
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setQuery('');
              setFilter('all');
            }}
          >
            Show all concepts
          </button>
        </EmptyState>
      ) : (
        <ol className="chapters">
          {visible.map((chapter, index) => {
            if (filtering && chapter.concepts.length === 0) return null;
            const isOpen = filtering || !closed.has(index);
            const all = chapters[index].concepts ?? [];
            const understood = all.filter((concept) => statusOf(concept) === 'established').length;
            return (
              <li key={`${chapter.title}-${index}`} className="chapter">
                <button type="button" className="chapter-header" aria-expanded={isOpen} onClick={() => toggle(index)} disabled={filtering}>
                  <span className="chapter-number">{index + 1}</span>
                  <span className="chapter-title">
                    <strong>{chapter.title}</strong>
                    {chapter.description && <span>{chapter.description}</span>}
                  </span>
                  <span className="chapter-count">
                    {understood}/{all.length}
                  </span>
                  <ChevronDown size={18} className="chevron" aria-hidden="true" />
                </button>
                {isOpen && (
                  <ul className="concepts">
                    {chapter.concepts.map((concept) => (
                      <ConceptRow key={conceptKey(concept)} course={course} concept={concept} status={statusOf(concept)} />
                    ))}
                  </ul>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}

function ConceptRow({ course, concept, status }: { course: Course; concept: Concept; status: MasteryStatus }) {
  const [open, setOpen] = useState(false);
  const evidence = course.mastery[conceptKey(concept)];
  const hasDetails =
    !!concept.learning_objective || !!concept.prerequisites?.length || !!concept.misconceptions?.length || !!concept.source_refs?.length;

  return (
    <li className={`concept${open ? ' open' : ''}`}>
      <div className="concept-main">
        <StatusBadge status={status} compact />
        <div className="concept-text">
          <h3>{concept.name}</h3>
          {concept.definition && <p>{concept.definition}</p>}
          {hasDetails && (
            <button type="button" className="link-button concept-more" aria-expanded={open} onClick={() => setOpen(!open)}>
              {open ? 'Hide details' : 'Details'}
            </button>
          )}
        </div>
        <Link to={learnPath(course.id, conceptKey(concept))} className="button button-small button-secondary concept-learn">
          {status === 'established' ? 'Review' : 'Learn'}
          <ArrowRight size={14} />
        </Link>
      </div>
      {open && (
        <dl className="concept-details">
          {concept.learning_objective && (
            <>
              <dt>Goal</dt>
              <dd>{concept.learning_objective}</dd>
            </>
          )}
          {!!concept.prerequisites?.length && (
            <>
              <dt>Learn first</dt>
              <dd>{concept.prerequisites.join(', ')}</dd>
            </>
          )}
          {!!concept.misconceptions?.length && (
            <>
              <dt>Common mistakes</dt>
              <dd>
                <ul>
                  {concept.misconceptions.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </dd>
            </>
          )}
          {!!concept.source_refs?.length && (
            <>
              <dt>Source</dt>
              <dd>{concept.source_refs.join('; ')}</dd>
            </>
          )}
          {evidence && evidence.total > 0 && (
            <>
              <dt>Your answers</dt>
              <dd>
                {evidence.correct} of {evidence.total} recent answers correct
              </dd>
            </>
          )}
        </dl>
      )}
    </li>
  );
}

/* ------------------------------------------------------------------------ */

function ProgressCard({ course }: { course: Course }) {
  const summary = course.mastery_summary;
  return (
    <section className="side-card" aria-labelledby="progress-heading">
      <h2 id="progress-heading">Your progress</h2>
      <p className="progress-big">
        <strong>{understoodPercent(summary)}%</strong> understood
      </p>
      <MasteryBar summary={summary} />
      <MasteryLegend summary={summary} />
    </section>
  );
}

function StudyPlanCard({ course, onPlan }: { course: Course; onPlan: (plan: StudyPlan) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const plan = course.study_plan;
  const conceptIds = new Set((course.knowledge_map.chapters ?? []).flatMap((chapter) => (chapter.concepts ?? []).map(conceptKey)));

  async function generate() {
    setBusy(true);
    setError('');
    try {
      onPlan(await coursesApi.createStudyPlan(course.id));
    } catch (cause) {
      setError(errorMessage(cause, 'Could not create a study plan.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="side-card" aria-labelledby="plan-heading">
      <div className="side-card-header">
        <h2 id="plan-heading">Study plan</h2>
        {plan && (
          <button type="button" className="icon-button icon-button-sm" onClick={() => void generate()} disabled={busy} aria-label="Update study plan" title="Update study plan">
            {busy ? <Spinner size={14} /> : <RotateCw size={14} />}
          </button>
        )}
      </div>
      {error && <Banner tone="error">{error}</Banner>}
      {plan ? (
        <>
          <p className="plan-summary">{plan.summary}</p>
          <ol className="plan-tasks">
            {plan.tasks.map((task, index) => (
              <li key={`${task.title}-${index}`} className={`priority-${task.priority}`}>
                <strong>{task.title}</strong>
                <p>{task.description}</p>
                {task.concept_id && conceptIds.has(task.concept_id) && (
                  <Link to={learnPath(course.id, task.concept_id)} className="text-link">
                    Open lesson <ArrowRight size={14} />
                  </Link>
                )}
              </li>
            ))}
          </ol>
          {plan.created_at && <p className="side-note">Updated {formatDate(plan.created_at).toLowerCase()}</p>}
        </>
      ) : (
        <>
          <p className="muted">Get a short list of what to study next, based on your answers so far.</p>
          <button type="button" className="button button-secondary button-block" onClick={() => void generate()} disabled={busy}>
            {busy ? <Spinner size={16} /> : <Sparkles size={16} />}
            {busy ? 'Planning…' : 'Create study plan'}
          </button>
        </>
      )}
    </section>
  );
}

function HistoryCard({ course }: { course: Course }) {
  if (!course.assessments.length) return null;
  return (
    <section className="side-card" aria-labelledby="history-heading">
      <h2 id="history-heading">Recent quizzes</h2>
      <ul className="history">
        {course.assessments.map((item) => {
          const label = item.kind === 'exam' ? 'Practice exam' : 'Knowledge check';
          const tone = item.percentage === null ? '' : item.percentage >= 70 ? 'good' : item.percentage >= 50 ? 'warn' : 'bad';
          return (
            <li key={item.id}>
              <Link to={`/${item.kind}/${item.id}`} className="history-item">
                <span>
                  <strong>{label}</strong>
                  <span>{formatDate(item.created_at)}</span>
                </span>
                {item.status === 'completed' ? (
                  <span className={`history-score score-text-${tone}`}>{item.percentage}%</span>
                ) : (
                  <span className="history-resume">Resume</span>
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function DocumentsCard({ course }: { course: Course }) {
  if (!course.documents.length) return null;
  return (
    <section className="side-card" aria-labelledby="docs-heading">
      <h2 id="docs-heading">Source files</h2>
      <ul className="documents">
        {course.documents.map((doc) => (
          <li key={doc.filename}>
            <FileText size={16} aria-hidden="true" />
            <span className="file-name" title={doc.filename}>
              {doc.filename}
            </span>
            <span className="muted">{plural(doc.pages, 'page')}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
