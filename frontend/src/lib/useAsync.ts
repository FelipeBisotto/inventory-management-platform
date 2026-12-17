import { useCallback, useEffect, useRef, useState, type DependencyList } from 'react';
import { type ApiError, toApiError } from '@/api/client';

interface AsyncState<T> {
  data: T | undefined;
  error: ApiError | undefined;
  loading: boolean;
  reload: () => void;
}

interface Result<T> {
  request: string;
  data?: T;
  error?: ApiError;
}

/**
 * Runs `load` on mount, whenever `deps` change and when `reload()` is called.
 * Responses of outdated requests are ignored, so fast filter changes never show stale data.
 * The previous data is kept while a new request is in flight, to avoid layout flicker.
 */
export function useAsync<T>(load: () => Promise<T>, deps: DependencyList): AsyncState<T> {
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  const [version, setVersion] = useState(0);
  const request = `${JSON.stringify(deps)}#${version}`;
  const [result, setResult] = useState<Result<T>>({ request: '' });

  useEffect(() => {
    let active = true;
    loadRef.current().then(
      (data) => active && setResult({ request, data }),
      (error: unknown) =>
        active && setResult((prev) => ({ request, data: prev.data, error: toApiError(error) })),
    );
    return () => {
      active = false;
    };
  }, [request]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);

  return {
    data: result.data,
    error: result.request === request ? result.error : undefined,
    loading: result.request !== request,
    reload,
  };
}
