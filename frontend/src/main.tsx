import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { ErrorBoundary } from './components/ErrorBoundary';
import { CoursesProvider } from './lib/courses';
import { HealthProvider } from './lib/health';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <BrowserRouter>
        <HealthProvider>
          <CoursesProvider>
            <App />
          </CoursesProvider>
        </HealthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  </React.StrictMode>,
);
