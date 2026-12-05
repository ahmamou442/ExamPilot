import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { systemApi } from '../api';
import type { Health } from '../types';

type HealthState = { health: Health | null; offline: boolean };

const HealthContext = createContext<HealthState>({ health: null, offline: false });

/** Checks whether the backend is up and whether AI is configured. */
export function HealthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<HealthState>({ health: null, offline: false });
  const offline = useRef(false);

  useEffect(() => {
    let active = true;

    function check() {
      systemApi
        .health()
        .then((health) => {
          offline.current = false;
          if (active) setState({ health, offline: false });
        })
        .catch(() => {
          offline.current = true;
          if (active) setState({ health: null, offline: true });
        });
    }

    check();
    // While the backend is offline, try again every 15 seconds.
    const timer = window.setInterval(() => {
      if (offline.current) check();
    }, 15_000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  return <HealthContext.Provider value={state}>{children}</HealthContext.Provider>;
}

export function useHealth(): HealthState {
  return useContext(HealthContext);
}
