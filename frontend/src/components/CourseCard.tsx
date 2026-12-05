import { useEffect, useRef, useState } from 'react';
import { CircleAlert, FileText, MoreHorizontal, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatDate, plural } from '../lib/format';
import type { CourseSummary } from '../types';
import { MasteryBar } from './Mastery';

export function CourseCard({ course, onDelete }: { course: CourseSummary; onDelete: (course: CourseSummary) => void }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const summary = course.mastery_summary;
  const failed = course.status === 'failed';

  // Close the menu when clicking outside it or pressing Escape.
  useEffect(() => {
    if (!menuOpen) return;
    function onPointer(event: PointerEvent) {
      if (!menuRef.current?.contains(event.target as Node)) setMenuOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setMenuOpen(false);
    }
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  }, [menuOpen]);

  return (
    <article className={`course-card${failed ? ' course-card-failed' : ''}`}>
      <div className="course-card-top">
        <span className="course-card-icon">{failed ? <CircleAlert size={18} /> : <FileText size={18} />}</span>
        <div className="menu-wrap" ref={menuRef}>
          <button
            type="button"
            className="icon-button"
            aria-label={`Options for ${course.title}`}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <MoreHorizontal size={18} />
          </button>
          {menuOpen && (
            <div className="menu" role="menu">
              <button
                type="button"
                role="menuitem"
                className="menu-item menu-item-danger"
                onClick={() => {
                  setMenuOpen(false);
                  onDelete(course);
                }}
              >
                <Trash2 size={16} /> Delete course
              </button>
            </div>
          )}
        </div>
      </div>

      <h3>
        <Link to={`/courses/${course.id}`} className="card-link">
          {course.title}
        </Link>
      </h3>

      {failed ? (
        <p className="course-card-text">Processing stopped before it finished. Delete it and upload the PDFs again.</p>
      ) : (
        <p className="course-card-text">{course.description || 'Open the course to see its knowledge map.'}</p>
      )}

      {!failed && (
        <div className="course-card-progress">
          <MasteryBar summary={summary} size="sm" />
          <div className="course-card-meta">
            <span>
              {summary.total ? `${summary.established} of ${plural(summary.total, 'concept')} understood` : 'No concepts yet'}
            </span>
            <span>{formatDate(course.created_at)}</span>
          </div>
        </div>
      )}
    </article>
  );
}
