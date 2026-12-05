import { useCallback, useEffect, useState } from 'react';
import { ApiError, errorMessage } from '../api';

/**
 * Loads data with `load()` when the component mounts (and when `key` changes).
 * Returns the data, loading and error state, and `reload()` to fetch again.
 */
export function useResource<T>(key: string, load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState(0);
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);
  const [loadedKey, setLoadedKey] = useState(key);

  // A new key means different data: never show the old data meanwhile.
  if (loadedKey !== key) {
    setLoadedKey(key);
    setData(null);
    setStatus(0);
  }

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    load()
      .then((value) => {
        if (active) setData(value);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setError(errorMessage(cause, 'Could not load this page.'));
        setStatus(cause instanceof ApiError ? cause.status : 0);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // `load` is recreated on every render; `key` says when to load again.
  }, [key, version]);

  const reload = useCallback(() => setVersion((value) => value + 1), []);

  return { data, setData, error, status, loading, reload };
}
