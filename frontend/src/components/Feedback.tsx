import type { ReactNode } from 'react';
import { CircleAlert, Info, LoaderCircle, RotateCw } from 'lucide-react';

export function Spinner({ size = 18 }: { size?: number }) {
  return <LoaderCircle className="spin" size={size} aria-hidden="true" />;
}

export function LoadingState({ label = 'Loading…', hint }: { label?: string; hint?: string }) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <Spinner size={22} />
      <p>{label}</p>
      {hint && <span>{hint}</span>}
    </div>
  );
}

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
  children,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  return (
    <div className="error-state" role="alert">
      <span className="error-state-icon">
        <CircleAlert size={22} />
      </span>
      <h2>{title}</h2>
      <p>{message}</p>
      <div className="row-actions">
        {onRetry && (
          <button type="button" className="button button-primary" onClick={onRetry}>
            <RotateCw size={16} /> Try again
          </button>
        )}
        {children}
      </div>
    </div>
  );
}

export function EmptyState({ icon, title, children, action }: { icon?: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty-state">
      {icon && <span className="empty-state-icon">{icon}</span>}
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

/** An inline message. `tone="error"` is announced to screen readers right away. */
export function Banner({
  tone = 'info',
  children,
  action,
}: {
  tone?: 'info' | 'error' | 'success' | 'warning';
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className={`banner banner-${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
      {tone === 'error' ? <CircleAlert size={18} /> : <Info size={18} />}
      <div className="banner-text">{children}</div>
      {action}
    </div>
  );
}
