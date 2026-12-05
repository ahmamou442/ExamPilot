import { Moon, Sun } from 'lucide-react';
import { useHealth } from '../lib/health';
import { useTheme } from '../hooks/useTheme';

/** Small pill showing whether the backend is online and which AI it uses. */
export function AiStatusPill() {
  const { health, offline } = useHealth();

  let tone = 'pending';
  let label = 'Connecting…';
  let title = 'Checking the ExamPilot server.';
  if (offline) {
    tone = 'offline';
    label = 'Server offline';
    title = 'The backend is not reachable. Start it with: python -m uvicorn app.main:app --reload';
  } else if (health?.ai_enabled) {
    tone = 'online';
    label = `AI on · ${health.provider === 'groq' ? 'Groq' : 'OpenAI'}`;
    title = `Using ${health.model}.`;
  } else if (health) {
    tone = 'demo';
    label = 'Demo mode';
    title = 'No AI key configured. Add OPENAI_API_KEY to backend/.env and restart the backend.';
  }

  return (
    <span className={`ai-pill ai-${tone}`} title={title}>
      <i aria-hidden="true" />
      {label}
    </span>
  );
}

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const next = theme === 'dark' ? 'light' : 'dark';
  return (
    <button type="button" className="icon-button" onClick={toggle} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}>
      {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}
