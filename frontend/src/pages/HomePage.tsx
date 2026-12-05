import { useState } from 'react';
import { ArrowRight, BookOpenCheck, FileUp, ListChecks, Plus, Sparkles } from 'lucide-react';
import { Link } from 'react-router-dom';
import { coursesApi, errorMessage, systemApi } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { CourseCard } from '../components/CourseCard';
import { Banner, ErrorState, LoadingState } from '../components/Feedback';
import { MasteryBar, MasteryLegend, StatusBadge } from '../components/Mastery';
import { RewardsPanel } from '../components/Rewards';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useResource } from '../hooks/useResource';
import { useCourses } from '../lib/courses';
import { useHealth } from '../lib/health';
import { greeting, learnPath, plural } from '../lib/format';
import type { CourseSummary, MasterySummary } from '../types';

export function HomePage() {
  useDocumentTitle('Home');
  const { courses, loading, error, refresh } = useCourses();
  const { health } = useHealth();
  const dashboard = useResource('dashboard', systemApi.dashboard);
  const [toDelete, setToDelete] = useState<CourseSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState('');

  async function confirmDelete() {
    if (!toDelete) return;
    setDeleting(true);
    setDeleteError('');
    try {
      await coursesApi.remove(toDelete.id);
      setToDelete(null);
      await refresh();
      dashboard.reload();
    } catch (cause) {
      setDeleteError(errorMessage(cause, 'Could not delete the course.'));
    } finally {
      setDeleting(false);
    }
  }

  if (loading) return <LoadingState label="Loading your courses…" />;
  if (error && courses.length === 0) return <ErrorState title="Can’t load your courses" message={error} onRetry={() => void refresh()} />;

  const ready = courses.filter((course) => course.status === 'ready');
  const total = ready.reduce(
    (sum, course) => {
      for (const key of ['established', 'uncertain', 'misconception', 'not_assessed', 'total'] as const) {
        sum[key] += course.mastery_summary[key];
      }
      return sum;
    },
    { established: 0, uncertain: 0, misconception: 0, not_assessed: 0, total: 0 } as MasterySummary,
  );
  const nextUp = dashboard.data?.next_up ?? [];
  const quizzesTaken = (dashboard.data?.courses ?? []).reduce((sum, c) => sum + c.exams_count + c.checks_count, 0);

  return (
    <>
      <header className="page-header">
        <div>
          <h1>{courses.length ? `${greeting()}.` : 'Welcome to ExamPilot'}</h1>
          <p className="lead">
            {courses.length
              ? 'Pick up where you left off, or add new course material.'
              : 'Turn your course PDFs into a map of what to learn, then test yourself until it sticks.'}
          </p>
        </div>
        {courses.length > 0 && (
          <Link to="/new" className="button button-primary">
            <Plus size={18} /> New course
          </Link>
        )}
      </header>

      {health?.demo_mode && (
        <Banner tone="warning">
          <strong>Demo mode.</strong> No AI key is configured, so questions and lessons are built from your PDF text only. Add{' '}
          <code>OPENAI_API_KEY</code> to <code>backend/.env</code> and restart the backend for the full experience.
        </Banner>
      )}
      {courses.length === 0 ? (
        <Onboarding />
      ) : (
        <>
          <section className="overview" aria-label="Your progress">
            <div className="overview-main">
              <div className="overview-numbers">
                <div>
                  <strong>{total.established}</strong>
                  <span>of {plural(total.total, 'concept')} understood</span>
                </div>
                <div>
                  <strong>{ready.length}</strong>
                  <span>{ready.length === 1 ? 'course' : 'courses'} ready</span>
                </div>
                <div>
                  <strong>{quizzesTaken}</strong>
                  <span>{quizzesTaken === 1 ? 'quiz' : 'quizzes'} taken</span>
                </div>
              </div>
              <MasteryBar summary={total} />
              <MasteryLegend summary={total} />
            </div>

            <div className="next-up">
              <h2>
                <Sparkles size={18} /> Study next
              </h2>
              {nextUp.length === 0 ? (
                <p className="muted">
                  {total.total > 0 && total.established === total.total
                    ? 'Every concept is understood. Take a practice exam to keep it fresh.'
                    : 'Take a knowledge check in a course to get suggestions here.'}
                </p>
              ) : (
                <ul className="next-up-list">
                  {nextUp.slice(0, 4).map((item) => (
                    <li key={`${item.course_id}-${item.concept_id}`}>
                      <Link to={learnPath(item.course_id, item.concept_id)} className="next-up-item">
                        <div>
                          <strong>{item.concept_id}</strong>
                          <span>{item.course_title}</span>
                        </div>
                        <StatusBadge status={item.status} />
                        <ArrowRight size={16} className="next-up-arrow" aria-hidden="true" />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          <RewardsPanel />

          <section className="section" aria-labelledby="courses-heading">
            <div className="section-header">
              <h2 id="courses-heading">Courses</h2>
              <span className="muted">{plural(courses.length, 'course')}</span>
            </div>
            {deleteError && <Banner tone="error">{deleteError}</Banner>}
            <div className="course-grid">
              {courses.map((course) => (
                <CourseCard key={course.id} course={course} onDelete={setToDelete} />
              ))}
              <Link to="/new" className="course-card course-card-add">
                <Plus size={22} />
                <span>Add a course</span>
              </Link>
            </div>
          </section>
        </>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this course?"
        confirmLabel="Delete course"
        danger
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onCancel={() => setToDelete(null)}
      >
        <p>
          “{toDelete?.title}” will be removed with its PDFs, quiz results and progress. This can’t be undone.
        </p>
      </ConfirmDialog>
    </>
  );
}

function Onboarding() {
  const steps = [
    { icon: <FileUp size={20} />, title: 'Upload your course', text: 'Add the PDFs from your class: slides, notes or handouts.' },
    { icon: <ListChecks size={20} />, title: 'Check what you know', text: 'A short quiz shows which concepts you understand and which you don’t.' },
    { icon: <BookOpenCheck size={20} />, title: 'Learn the gaps', text: 'Guided lessons and practice exams focus on what you got wrong.' },
  ];
  return (
    <section className="onboarding">
      <ol className="steps">
        {steps.map((step, index) => (
          <li key={step.title}>
            <span className="step-icon">{step.icon}</span>
            <div>
              <span className="step-number">Step {index + 1}</span>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <Link to="/new" className="button button-primary button-lg">
        <Plus size={18} /> Add your first course
      </Link>
    </section>
  );
}
