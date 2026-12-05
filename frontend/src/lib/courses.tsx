import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { coursesApi, errorMessage } from '../api';
import type { CourseSummary } from '../types';

type CoursesState = {
  courses: CourseSummary[];
  loading: boolean;
  error: string;
  refresh: () => Promise<void>;
};

const CoursesContext = createContext<CoursesState | null>(null);

/** Keeps the course list in one place so the sidebar and pages stay in sync. */
export function CoursesProvider({ children }: { children: ReactNode }) {
  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try {
      setCourses(await coursesApi.list());
      setError('');
    } catch (cause) {
      setError(errorMessage(cause, 'Could not load your courses.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return <CoursesContext.Provider value={{ courses, loading, error, refresh }}>{children}</CoursesContext.Provider>;
}

export function useCourses(): CoursesState {
  const value = useContext(CoursesContext);
  if (!value) throw new Error('useCourses must be used inside <CoursesProvider>.');
  return value;
}
