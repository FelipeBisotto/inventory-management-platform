import axios, { AxiosError } from 'axios';

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1';

export const http = axios.create({
  baseURL: API_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 15_000,
});

/** Error raised by every API call, carrying the message the backend wrote for the user. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;

  constructor(message: string, status: number, code: string, requestId?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

interface ErrorBody {
  error?: { code?: string; message?: string };
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof AxiosError) {
    if (!error.response) {
      return new ApiError(
        'Could not reach the server. Check that the API is running.',
        0,
        'network_error',
      );
    }
    const body = error.response.data as ErrorBody | undefined;
    return new ApiError(
      body?.error?.message ?? 'Unexpected error. Please try again.',
      error.response.status,
      body?.error?.code ?? 'unknown_error',
      error.response.headers['x-request-id'] as string | undefined,
    );
  }
  return new ApiError('Unexpected error. Please try again.', 0, 'unknown_error');
}

// All errors leave the API layer as ApiError, so pages only deal with one error type.
http.interceptors.response.use(
  (response) => response,
  (error: unknown) => Promise.reject(toApiError(error)),
);
