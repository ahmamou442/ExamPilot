import { Component, type ErrorInfo, type ReactNode } from 'react';

type State = { error: Error | null };

/** Shows a friendly screen instead of a blank page if a component crashes. */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('ExamPilot crashed:', error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="error-state" role="alert" style={{ marginTop: '15vh' }}>
        <h2>This page ran into a problem</h2>
        <p>{this.state.error.message || 'An unexpected error happened.'}</p>
        <div className="row-actions">
          <button type="button" className="button button-primary" onClick={() => window.location.reload()}>
            Reload page
          </button>
          <a className="button button-ghost" href="/">
            Go home
          </a>
        </div>
      </div>
    );
  }
}
