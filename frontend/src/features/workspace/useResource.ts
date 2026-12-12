import { useEffect, useReducer, useState } from 'react';

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [version, reload] = useReducer((count: number) => count + 1, 0);
  const [result, setResult] = useState<{
    load: typeof load;
    version: number;
    data?: T;
    error?: Error;
  }>();

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).then(
      data => { if (!controller.signal.aborted) setResult({ load, version, data }); },
      error => {
        if (!controller.signal.aborted) {
          setResult({ load, version, error: error instanceof Error ? error : new Error('Request failed.') });
        }
      },
    );
    return () => controller.abort();
  }, [load, version]);

  const current = result?.load === load ? result : undefined;
  const loading = !current || current.version !== version;
  return { data: current?.data, error: loading ? undefined : current?.error, loading, reload };
}
