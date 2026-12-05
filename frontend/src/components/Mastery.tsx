import { STATUS_HELP, STATUS_LABEL } from '../lib/format';
import type { MasteryStatus, MasterySummary } from '../types';

const ORDER: MasteryStatus[] = ['established', 'uncertain', 'misconception', 'not_assessed'];

export function StatusBadge({ status, compact = false }: { status: MasteryStatus; compact?: boolean }) {
  return (
    <span className={`status-badge status-${status}`} title={STATUS_HELP[status]}>
      <i aria-hidden="true" />
      {compact ? <span className="visually-hidden">{STATUS_LABEL[status]}</span> : STATUS_LABEL[status]}
    </span>
  );
}

/** One horizontal bar split by mastery status. */
export function MasteryBar({ summary, size = 'md' }: { summary: MasterySummary; size?: 'sm' | 'md' }) {
  const total = summary.total || 0;
  const label = total
    ? `${summary.established} of ${total} concepts understood, ${summary.uncertain} shaky, ${summary.misconception} need work, ${summary.not_assessed} not started`
    : 'No concepts yet';

  return (
    <div className={`mastery-bar mastery-bar-${size}`} role="img" aria-label={label}>
      {total > 0 &&
        ORDER.map((status) =>
          summary[status] ? (
            <span key={status} className={`bar-${status}`} style={{ flexGrow: summary[status] }} />
          ) : null,
        )}
    </div>
  );
}

export function MasteryLegend({ summary }: { summary: MasterySummary }) {
  return (
    <ul className="mastery-legend">
      {ORDER.map((status) => (
        <li key={status}>
          <i className={`dot-${status}`} aria-hidden="true" />
          <span>{STATUS_LABEL[status]}</span>
          <strong>{summary[status]}</strong>
        </li>
      ))}
    </ul>
  );
}

export function understoodPercent(summary: MasterySummary): number {
  return summary.total ? Math.round((summary.established / summary.total) * 100) : 0;
}
