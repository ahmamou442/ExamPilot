import { useEffect, useState, type ReactNode } from 'react';
import { House, Menu, Plus, X } from 'lucide-react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useCourses } from '../lib/courses';
import { AiStatusPill, ThemeToggle } from './AppStatus';
import { LogoMark } from './Logo';
import { SidebarRewards } from './Rewards';
import { understoodPercent } from './Mastery';

/** Main layout: sidebar with navigation and the course list. */
export function AppLayout({ children }: { children: ReactNode }) {
  const { courses } = useCourses();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  // Close the mobile menu after navigating.
  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  // Close the mobile menu with Escape.
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [menuOpen]);

  const navClass = ({ isActive }: { isActive: boolean }) => `nav-link${isActive ? ' active' : ''}`;

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <header className="mobile-bar">
        <Link to="/" className="brand">
          <LogoMark size={30} />
          <span>ExamPilot</span>
        </Link>
        <button
          type="button"
          className="icon-button"
          aria-label={menuOpen ? 'Close menu' : 'Open menu'}
          aria-expanded={menuOpen}
          aria-controls="sidebar"
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </header>

      {menuOpen && <div className="sidebar-backdrop" onClick={() => setMenuOpen(false)} aria-hidden="true" />}

      <aside id="sidebar" className={`sidebar${menuOpen ? ' open' : ''}`}>
        <Link to="/" className="brand sidebar-brand">
          <LogoMark />
          <span>ExamPilot</span>
        </Link>

        <nav className="sidebar-nav" aria-label="Main">
          <NavLink to="/" end className={navClass}>
            <House size={18} /> Home
          </NavLink>
          <NavLink to="/new" className={navClass}>
            <Plus size={18} /> New course
          </NavLink>
        </nav>

        <div className="sidebar-section">
          <h2 className="sidebar-heading">Your courses</h2>
          {courses.length === 0 ? (
            <p className="sidebar-empty">Courses you add appear here.</p>
          ) : (
            <ul className="sidebar-courses">
              {courses.map((course) => (
                <li key={course.id}>
                  <NavLink to={`/courses/${course.id}`} className={navClass} title={course.title}>
                    <span className="sidebar-course-title">{course.title}</span>
                    {course.status === 'ready' ? (
                      <span className="sidebar-course-meta">{understoodPercent(course.mastery_summary)}%</span>
                    ) : (
                      <span className="sidebar-course-meta">{course.status === 'failed' ? 'Failed' : '…'}</span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          )}
        </div>

        <SidebarRewards />

        <div className="sidebar-footer">
          <AiStatusPill />
          <ThemeToggle />
        </div>
      </aside>

      <main className="main" id="main-content" tabIndex={-1}>
        <div className="page">{children}</div>
      </main>
    </div>
  );
}
