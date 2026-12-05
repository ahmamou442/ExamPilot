import type { MasteryStatus } from '../types';

export const STATUS_LABEL: Record<MasteryStatus, string> = {
  established: 'Understood',
  uncertain: 'Shaky',
  misconception: 'Needs work',
  not_assessed: 'Not started',
};

export const STATUS_HELP: Record<MasteryStatus, string> = {
  established: 'You answered most recent questions on this correctly.',
  uncertain: 'Some right answers, but not enough to be sure yet.',
  misconception: 'Your recent answers on this were mostly wrong.',
  not_assessed: 'No questions answered on this yet.',
};

export function formatDate(value?: string | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const days = Math.floor((Date.now() - date.getTime()) / 86_400_000);
  if (days === 0) return `Today, ${date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}`;
  if (days === 1) return 'Yesterday';
  if (days < 7) return `${days} days ago`;
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function plural(count: number, word: string, many = `${word}s`): string {
  return `${count} ${count === 1 ? word : many}`;
}

export function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 5) return 'Studying late';
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

/** Short feedback sentence for a quiz score. */
export function scoreMessage(percentage: number): string {
  if (percentage >= 90) return 'Excellent. You clearly know this material.';
  if (percentage >= 70) return 'Solid work. A few gaps left to close.';
  if (percentage >= 50) return 'Good start. Review the concepts below and try again.';
  return 'Now you know where to focus. Start with the concepts below.';
}

export function learnPath(courseId: string, conceptId: string): string {
  return `/learn/${encodeURIComponent(courseId)}/${encodeURIComponent(conceptId)}`;
}
