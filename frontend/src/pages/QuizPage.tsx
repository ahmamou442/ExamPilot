import { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, ClipboardList, Keyboard, X } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { assessmentApi, errorMessage } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { Banner, ErrorState, LoadingState, Spinner } from '../components/Feedback';
import { FocusLayout } from '../components/FocusLayout';
import { ScoreRing } from '../components/ScoreRing';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useResource } from '../hooks/useResource';
import { useCourses } from '../lib/courses';
import { learnPath, plural, scoreMessage } from '../lib/format';
import type { Assessment, AssessmentKind, QuizResult } from '../types';

const KIND_LABEL: Record<AssessmentKind, string> = { diagnostic: 'Knowledge check', exam: 'Practice exam' };

// Exam answers are kept in the browser until the exam is submitted,
// so a page refresh does not lose them.
function examStorageKey(examId: string) {
  return `exampilot-exam-${examId}`;
}

function loadSavedAnswers(examId: string): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(examStorageKey(examId)) || '{}') as Record<string, string>;
  } catch {
    return {};
  }
}

export function QuizPage({ kind }: { kind: AssessmentKind }) {
  const { id = '' } = useParams();
  const load = () => (kind === 'diagnostic' ? assessmentApi.getDiagnostic(id) : assessmentApi.getExam(id));
  const { data, error, status, loading, reload } = useResource(`${kind}-${id}`, load);
  useDocumentTitle(KIND_LABEL[kind]);

  if (loading && !data) {
    return (
      <FocusLayout exitTo="/" title={KIND_LABEL[kind]}>
        <LoadingState label="Loading your questions…" />
      </FocusLayout>
    );
  }
  if (error || !data) {
    return (
      <FocusLayout exitTo="/" title={KIND_LABEL[kind]}>
        <ErrorState
          title={status === 404 ? `${KIND_LABEL[kind]} not found` : 'Can’t load the questions'}
          message={status === 404 ? 'It may belong to a course that was deleted.' : error}
          onRetry={status === 404 ? undefined : reload}
        />
      </FocusLayout>
    );
  }
  return <Quiz key={data.id} assessment={data} kind={kind} />;
}

function Quiz({ assessment, kind }: { assessment: Assessment; kind: AssessmentKind }) {
  const { refresh: refreshCourses } = useCourses();
  const questions = assessment.questions;
  const exitTo = `/courses/${assessment.course_id}`;

  const [answers, setAnswers] = useState<Record<string, string>>(() =>
    kind === 'exam' ? { ...loadSavedAnswers(assessment.id), ...assessment.answers } : assessment.answers,
  );
  // Diagnostic answers already stored on the server.
  const [saved, setSaved] = useState<Record<string, string>>(assessment.answers);
  const [index, setIndex] = useState(() => {
    const first = questions.findIndex((question) => !assessment.answers[question.id]);
    return first === -1 ? 0 : first;
  });
  const [result, setResult] = useState<QuizResult | null>(assessment.results);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [confirmSubmit, setConfirmSubmit] = useState(false);

  const current = questions[index];
  const answeredCount = questions.filter((question) => answers[question.id]).length;
  // What the progress line shows: saved answers for a check, chosen answers for an exam.
  const doneCount = kind === 'diagnostic' ? questions.filter((question) => saved[question.id]).length : answeredCount;
  const isLast = index === questions.length - 1;

  useEffect(() => {
    if (kind === 'exam' && !result) localStorage.setItem(examStorageKey(assessment.id), JSON.stringify(answers));
  }, [answers, assessment.id, kind, result]);

  const finish = useCallback(
    (value: QuizResult) => {
      setResult(value);
      if (kind === 'exam') localStorage.removeItem(examStorageKey(assessment.id));
      window.scrollTo({ top: 0 });
      void refreshCourses();
    },
    [assessment.id, kind, refreshCourses],
  );

  const submitExam = useCallback(async () => {
    setConfirmSubmit(false);
    setBusy(true);
    setError('');
    try {
      finish(await assessmentApi.submitExam(assessment.id, answers));
    } catch (cause) {
      setError(errorMessage(cause, 'Could not submit the exam.'));
    } finally {
      setBusy(false);
    }
  }, [answers, assessment.id, finish]);

  const next = useCallback(async () => {
    if (!current || !answers[current.id] || busy) return;
    setError('');

    if (kind === 'diagnostic') {
      // Every diagnostic answer is saved on the server right away.
      const nowSaved = { ...saved, [current.id]: answers[current.id] };
      if (saved[current.id] !== answers[current.id]) {
        setBusy(true);
        try {
          const response = await assessmentApi.answerDiagnostic(assessment.id, current.id, answers[current.id]);
          setSaved(nowSaved);
          if (response.completed && response.results) {
            finish(response.results);
            return;
          }
        } catch (cause) {
          setError(errorMessage(cause, 'Could not save your answer.'));
          return;
        } finally {
          setBusy(false);
        }
      }
      // Go to the next question without a saved answer.
      const after = questions.findIndex((question, i) => i > index && !nowSaved[question.id]);
      const anyLeft = questions.findIndex((question) => !nowSaved[question.id]);
      setIndex(after !== -1 ? after : anyLeft !== -1 ? anyLeft : index);
      return;
    }

    if (!isLast) {
      setIndex(index + 1);
    } else if (answeredCount < questions.length) {
      setConfirmSubmit(true);
    } else {
      void submitExam();
    }
  }, [answers, answeredCount, assessment.id, busy, current, finish, index, isLast, kind, questions, saved, submitExam]);

  // Keyboard shortcuts: A-D or 1-4 to choose, Enter to continue, arrows to move.
  useEffect(() => {
    if (result || confirmSubmit) return;
    function onKey(event: KeyboardEvent) {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const target = event.target as HTMLElement;
      // Typing in a text field must not trigger shortcuts (answer radios are fine).
      if (target.closest('input:not([type="radio"]), textarea, select')) return;
      if (!current) return;
      const onRadio = target.matches('input[type="radio"]');

      const keys = Object.keys(current.options);
      const key = event.key.toUpperCase();
      const byLetter = keys.indexOf(key);
      const byNumber = /^[1-9]$/.test(key) ? Number(key) - 1 : -1;
      const choice = byLetter !== -1 ? byLetter : byNumber;

      if (choice !== -1 && choice < keys.length) {
        event.preventDefault();
        setAnswers((value) => ({ ...value, [current.id]: keys[choice] }));
      } else if (event.key === 'Enter' && !target.closest('button, a')) {
        event.preventDefault();
        void next();
      } else if (onRadio) {
        // Arrow keys on a focused answer move between answers (browser default).
      } else if (event.key === 'ArrowLeft' && index > 0) {
        setIndex(index - 1);
      } else if (event.key === 'ArrowRight' && index < questions.length - 1 && answers[current.id]) {
        void next();
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [answers, confirmSubmit, current, index, next, questions.length, result]);

  const progress = (
    <div className="question-dots" aria-label="Questions">
      {questions.map((question, i) => (
        <button
          key={question.id}
          type="button"
          className={`question-dot${i === index ? ' current' : ''}${answers[question.id] ? ' answered' : ''}`}
          aria-label={`Question ${i + 1}${answers[question.id] ? ', answered' : ''}`}
          aria-current={i === index ? 'step' : undefined}
          onClick={() => setIndex(i)}
          disabled={!!result || busy}
        />
      ))}
    </div>
  );

  if (result) {
    return (
      <FocusLayout exitTo={exitTo} exitLabel="Back to course" title={KIND_LABEL[kind]} subtitle={assessment.course_title}>
        <Results result={result} assessment={assessment} kind={kind} />
      </FocusLayout>
    );
  }

  if (!questions.length || !current) {
    return (
      <FocusLayout exitTo={exitTo} title={KIND_LABEL[kind]}>
        <ErrorState title="No questions" message="This quiz has no questions. Go back and start a new one." />
      </FocusLayout>
    );
  }

  const optionKeys = Object.keys(current.options);
  const lastToSave = questions.every((question) => question.id === current.id || saved[question.id]);
  let nextLabel = 'Next';
  if (kind === 'exam' && isLast) nextLabel = 'Submit exam';
  if (kind === 'diagnostic' && lastToSave) nextLabel = 'See results';

  return (
    <FocusLayout exitTo={exitTo} title={KIND_LABEL[kind]} subtitle={assessment.course_title} progress={progress}>
      <div className="quiz">
        <div className="quiz-meta">
          <span>
            Question {index + 1} of {questions.length}
          </span>
          <span>
            {doneCount} of {questions.length} {kind === 'diagnostic' ? 'saved' : 'answered'}
          </span>
        </div>

        <fieldset className="question" key={current.id}>
          <legend>
            <span className="question-concept">{current.concept_id}</span>
            <span className="question-text">{current.question}</span>
          </legend>
          {current.demo && <p className="demo-note">Demo question built from your course text (no AI key configured).</p>}

          <div className="options">
            {optionKeys.map((key) => {
              const selected = answers[current.id] === key;
              return (
                <label key={key} className={`option${selected ? ' selected' : ''}`}>
                  <input
                    type="radio"
                    name={`question-${current.id}`}
                    value={key}
                    checked={selected}
                    onChange={() => setAnswers((value) => ({ ...value, [current.id]: key }))}
                    className="visually-hidden"
                  />
                  <span className="option-key" aria-hidden="true">
                    {key}
                  </span>
                  <span className="option-text">{current.options[key]}</span>
                  {selected && <Check size={18} className="option-check" aria-hidden="true" />}
                </label>
              );
            })}
          </div>
        </fieldset>

        {error && <Banner tone="error">{error}</Banner>}

        <div className="quiz-actions">
          <button type="button" className="button button-ghost" onClick={() => setIndex(index - 1)} disabled={index === 0 || busy}>
            <ArrowLeft size={16} /> Previous
          </button>
          <span className="keyboard-hint">
            <Keyboard size={14} aria-hidden="true" /> Press A–{optionKeys[optionKeys.length - 1]} to answer, Enter to continue
          </span>
          <button type="button" className="button button-primary" onClick={() => void next()} disabled={!answers[current.id] || busy}>
            {busy && <Spinner size={16} />}
            {nextLabel}
            {!busy && <ArrowRight size={16} />}
          </button>
        </div>
      </div>

      <ConfirmDialog
        open={confirmSubmit}
        title="Submit with unanswered questions?"
        confirmLabel="Submit exam"
        onConfirm={() => void submitExam()}
        onCancel={() => setConfirmSubmit(false)}
      >
        <p>
          {plural(questions.length - answeredCount, 'question')} {questions.length - answeredCount === 1 ? 'has' : 'have'} no answer
          and will count as wrong.
        </p>
      </ConfirmDialog>
    </FocusLayout>
  );
}

/* ------------------------------------------------------------------------ */

function Results({ result, assessment, kind }: { result: QuizResult; assessment: Assessment; kind: AssessmentKind }) {
  const navigate = useNavigate();
  const [onlyMistakes, setOnlyMistakes] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');

  const concepts = useMemo(
    () =>
      Object.entries(result.concept_performance)
        .map(([name, stats]) => ({ name, ...stats, ratio: stats.total ? stats.correct / stats.total : 0 }))
        .sort((a, b) => a.ratio - b.ratio),
    [result.concept_performance],
  );
  const weakest = concepts.find((concept) => concept.ratio < 1);
  const details = onlyMistakes ? result.details.filter((item) => !item.correct) : result.details;

  async function newExam() {
    setStarting(true);
    setError('');
    try {
      const exam = await assessmentApi.createExam(assessment.course_id, 8);
      navigate(`/exam/${exam.id}`);
    } catch (cause) {
      setError(errorMessage(cause, 'Could not create a new exam.'));
      setStarting(false);
    }
  }

  return (
    <div className="results">
      <section className="results-hero">
        <ScoreRing percentage={result.percentage} />
        <div>
          <h1>{scoreMessage(result.percentage)}</h1>
          <p className="lead">
            You got {result.score} of {result.total} questions right.
          </p>
          <div className="row-actions">
            {weakest && (
              <Link to={learnPath(assessment.course_id, weakest.name)} className="button button-primary">
                Learn {weakest.name} <ArrowRight size={16} />
              </Link>
            )}
            <button type="button" className="button button-secondary" onClick={() => void newExam()} disabled={starting}>
              {starting ? <Spinner size={16} /> : <ClipboardList size={16} />}
              {starting ? 'Writing exam…' : kind === 'exam' ? 'New practice exam' : 'Take a practice exam'}
            </button>
          </div>
          {error && <Banner tone="error">{error}</Banner>}
        </div>
      </section>

      <section className="results-section" aria-labelledby="by-concept">
        <h2 id="by-concept">By concept</h2>
        <ul className="concept-scores">
          {concepts.map((concept) => {
            const tone = concept.ratio >= 0.75 ? 'good' : concept.ratio >= 0.5 ? 'warn' : 'bad';
            return (
              <li key={concept.name}>
                <span className="concept-score-name">{concept.name}</span>
                <span className="concept-score-bar" aria-hidden="true">
                  <span className={`fill-${tone}`} style={{ width: `${Math.max(4, concept.ratio * 100)}%` }} />
                </span>
                <span className="concept-score-value">
                  {concept.correct}/{concept.total}
                </span>
                {concept.ratio < 1 ? (
                  <Link to={learnPath(assessment.course_id, concept.name)} className="text-link">
                    Learn
                  </Link>
                ) : (
                  <span className="concept-score-ok">
                    <Check size={16} aria-label="All correct" />
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <section className="results-section" aria-labelledby="review">
        <div className="section-header">
          <h2 id="review">Review your answers</h2>
          <label className="toggle">
            <input type="checkbox" checked={onlyMistakes} onChange={(event) => setOnlyMistakes(event.target.checked)} />
            <span>Only mistakes</span>
          </label>
        </div>
        {details.length === 0 && <p className="muted">No mistakes. Nice work.</p>}
        <ol className="review-list">
          {details.map((item) => {
            const number = result.details.indexOf(item) + 1;
            return (
              <li key={item.question_id} className={`review-item ${item.correct ? 'is-correct' : 'is-wrong'}`}>
                <div className="review-head">
                  <span className="review-icon" aria-label={item.correct ? 'Correct' : 'Wrong'}>
                    {item.correct ? <Check size={16} /> : <X size={16} />}
                  </span>
                  <p>
                    <span className="muted">{number}. </span>
                    {item.question}
                  </p>
                </div>
                {item.options && (
                  <ul className="review-options">
                    {Object.entries(item.options).map(([key, text]) => {
                      const isAnswer = key === item.correct_answer;
                      const isChosen = key === item.answer;
                      return (
                        <li key={key} className={isAnswer ? 'right' : isChosen ? 'chosen-wrong' : ''}>
                          <span className="option-key">{key}</span>
                          <span>{text}</span>
                          {isAnswer && <span className="review-tag">Correct answer</span>}
                          {isChosen && !isAnswer && <span className="review-tag">Your answer</span>}
                        </li>
                      );
                    })}
                  </ul>
                )}
                {!item.answer && <p className="muted">Not answered.</p>}
                {item.explanation && <p className="review-explanation">{item.explanation}</p>}
                {!!item.source_refs?.length && <p className="review-source">Source: {item.source_refs.join('; ')}</p>}
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}
