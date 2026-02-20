import { describe, expect, it, vi, beforeEach } from 'vitest';
import { waitFor } from '@testing-library/react';
import { renderHookWithQuery } from '../../../../test/test-utils';
import { suggestionsKeys } from '../api/query-keys';
import { ApiError } from '../api/client';
import { useApproveSuggestion } from './use-approve-suggestion';

const mockApproveSuggestion = vi.fn();

vi.mock('../api/suggestions', () => ({
  approveSuggestion: (input: { data: { id: string } }) => mockApproveSuggestion(input),
}));

describe('useApproveSuggestion', () => {
  beforeEach(() => {
    mockApproveSuggestion.mockClear();
  });

  it('calls approveSuggestion with correct ID', async () => {
    mockApproveSuggestion.mockResolvedValueOnce({
      success: true,
      id: 'test-id-123',
    });

    const { result } = renderHookWithQuery(() => useApproveSuggestion());

    result.current.mutate('test-id-123');

    await waitFor(() => {
      expect(mockApproveSuggestion).toHaveBeenCalledWith({ data: { id: 'test-id-123' } });
    });
  });

  it('invalidates suggestions cache on success', async () => {
    mockApproveSuggestion.mockResolvedValueOnce({
      success: true,
      id: 'test-id-123',
    });

    const { result, queryClient } = renderHookWithQuery(() => useApproveSuggestion());
    
    queryClient.setQueryData(suggestionsKeys.all, { items: [] });
    const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries');

    result.current.mutate('test-id-123');

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });

    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: suggestionsKeys.all });
    
    invalidateSpy.mockRestore();
  });

  it('returns success result on completion', async () => {
    mockApproveSuggestion.mockResolvedValueOnce({
      success: true,
      id: 'test-id-123',
    });

    const { result } = renderHookWithQuery(() => useApproveSuggestion());

    result.current.mutate('test-id-123');

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });

    expect(result.current.data).toEqual({
      success: true,
      id: 'test-id-123',
    });
  });

  it('returns error state on failure', async () => {
    mockApproveSuggestion.mockRejectedValueOnce(
      new ApiError(500, 'Internal server error')
    );

    const { result } = renderHookWithQuery(() => useApproveSuggestion());

    result.current.mutate('test-id-123');

    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });

    expect(result.current.error).toBeInstanceOf(ApiError);
    expect(result.current.error?.status).toBe(500);
  });

  it('returns loading state during mutation', async () => {
    let resolveMutation: (value: { success: boolean; id: string }) => void;
    const mutationPromise = new Promise<{ success: boolean; id: string }>((resolve) => {
      resolveMutation = resolve;
    });

    mockApproveSuggestion.mockReturnValueOnce(mutationPromise);

    const { result } = renderHookWithQuery(() => useApproveSuggestion());

    result.current.mutate('test-id-123');

    await waitFor(() => {
      expect(result.current.isPending).toBe(true);
    });

    resolveMutation!({
      success: true,
      id: 'test-id-123',
    });

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true);
    });
  });

  it('handles 409 conflict error', async () => {
    mockApproveSuggestion.mockRejectedValueOnce(
      new ApiError(409, 'Suggestion already processed', { status: 'already_decided' })
    );

    const { result } = renderHookWithQuery(() => useApproveSuggestion());

    result.current.mutate('test-id-123');

    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });

    expect(result.current.error).toBeInstanceOf(ApiError);
    expect(result.current.error?.status).toBe(409);
    expect(result.current.error?.message).toBe('Suggestion already processed');
  });
});
