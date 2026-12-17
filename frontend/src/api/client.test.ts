import { AxiosError, AxiosHeaders } from 'axios';
import { ApiError, toApiError } from './client';

const response = (status: number, data: unknown) =>
  new AxiosError('failed', 'ERR', undefined, undefined, {
    status,
    data,
    statusText: '',
    headers: { 'x-request-id': 'req-1' },
    config: { headers: new AxiosHeaders() },
  });

describe('toApiError', () => {
  it('uses the message and code written by the backend', () => {
    const error = toApiError(
      response(422, { error: { code: 'insufficient_stock', message: 'Insufficient stock' } }),
    );
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 422,
      code: 'insufficient_stock',
      message: 'Insufficient stock',
      requestId: 'req-1',
    });
  });

  it('explains network failures', () => {
    const error = toApiError(new AxiosError('Network Error'));
    expect(error.code).toBe('network_error');
    expect(error.message).toMatch(/could not reach the server/i);
  });

  it('falls back to a generic message', () => {
    expect(toApiError(response(500, 'oops')).message).toMatch(/unexpected error/i);
    expect(toApiError(new Error('x')).code).toBe('unknown_error');
  });
});
