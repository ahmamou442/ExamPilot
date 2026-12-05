import type { ReactNode } from 'react';
import { X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ThemeToggle } from './AppStatus';
import { LogoMark } from './Logo';

/** Distraction-free layout for quizzes and lessons. */
export function FocusLayout({
  exitTo,
  exitLabel = 'Exit',
  title,
  subtitle,
  progress,
  children,
}: {
  exitTo: string;
  exitLabel?: string;
  title?: string;
  subtitle?: string;
  progress?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="focus-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="focus-bar">
        <Link to={exitTo} className="focus-exit" aria-label={exitLabel}>
          <X size={18} />
          <span>{exitLabel}</span>
        </Link>
        <div className="focus-title">
          <LogoMark size={24} />
          <div>
            {title && <strong>{title}</strong>}
            {subtitle && <span>{subtitle}</span>}
          </div>
        </div>
        <ThemeToggle />
        {progress && <div className="focus-progress">{progress}</div>}
      </header>
      <main className="focus-main" id="main-content" tabIndex={-1}>
        {children}
      </main>
    </div>
  );
}
