import { describe, it, expect, vi, beforeEach } from 'vitest';
import { apiFetch, ApiError } from './client';

describe('apiFetch', () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  describe('error handling', () => {
    it('throws ApiError with correct status on HTTP errors (401, 404, 409, 500)', async () => {
      const errorCodes = [401, 404, 409, 500];

      for (const status of errorCodes) {
        global.fetch = vi.fn().mockResolvedValue({
          ok: false,
          status,
          json: vi.fn().mockResolvedValue({ detail: 'Error occurred' }),
        });

        await expect(apiFetch('/test')).rejects.toThrow(ApiError);
        await expect(apiFetch('/test')).rejects.toThrow('Error occurred');

        try {
          await apiFetch('/test');
        } catch (error) {
          expect(error).toBeInstanceOf(ApiError);
          expect((error as ApiError).status).toBe(status);
        }
      }
    });

    it('extracts detail field from error JSON response', async () => {
      global.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: vi.fn().mockResolvedValue({ detail: 'Custom error message' }),
      });

      await expect(apiFetch('/test')).rejects.toThrow('Custom error message');

      try {
        await apiFetch('/test');
      } catch (error) {
        expect(error).toBeInstanceOf(ApiError);
        expect((error as ApiError).message).toBe('Custom error message');
      }
    });

    it('falls back to generic message if no detail field', async () => {
      global.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        json: vi.fn().mockResolvedValue({ error: 'Server error' }),
      });

      const expectedMessage = 'Request failed with status 500';
      await expect(apiFetch('/test')).rejects.toThrow(expectedMessage);

      try {
        await apiFetch('/test');
      } catch (error) {
        expect(error).toBeInstanceOf(ApiError);
        expect((error as ApiError).message).toBe(expectedMessage);
        expect((error as ApiError).details).toEqual({ error: 'Server error' });
      }
    });
  });

  describe('ApiError class', () => {
    it('preserves status, message, and details properties', () => {
      const error = new ApiError(404, 'Not found', { resource: 'user' });

      expect(error.name).toBe('ApiError');
      expect(error.status).toBe(404);
      expect(error.message).toBe('Not found');
      expect(error.details).toEqual({ resource: 'user' });
      expect(error).toBeInstanceOf(Error);
    });

    it('works without details', () => {
      const error = new ApiError(500, 'Server error');

      expect(error.status).toBe(500);
      expect(error.message).toBe('Server error');
      expect(error.details).toBeUndefined();
    });
  });

  describe('successful responses', () => {
    it('handles 204 No Content and returns undefined', async () => {
      global.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 204,
        json: vi.fn(),
      });

      const result = await apiFetch<undefined>('/test');
      expect(result).toBeUndefined();
    });

    it('returns JSON on successful response', async () => {
      const mockData = { id: 1, name: 'Test' };
      global.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: vi.fn().mockResolvedValue(mockData),
      });

      const result = await apiFetch<typeof mockData>('/test');
      expect(result).toEqual(mockData);
    });

    it('passes options to fetch', async () => {
      const mockData = { success: true };
      global.fetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: vi.fn().mockResolvedValue(mockData),
      });

      const options: RequestInit = {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: 'test' }),
      };

      await apiFetch('/test', options);
      expect(global.fetch).toHaveBeenCalledWith(expect.any(String), expect.any(Object));
    });
  });
});
