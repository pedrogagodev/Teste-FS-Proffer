import { describe, expect, it, vi, beforeEach } from 'vitest';
import { waitFor } from '@testing-library/react';
import { useSuggestions } from './use-suggestions';
import { renderHookWithQuery } from '../../../../test/test-utils';
import { suggestionsKeys } from '../api/query-keys';
import { mockSuggestionDto } from '../../../../test/factories';
import type { SuggestionDto } from '../api/suggestions.contracts';
import type { SuggestionsPage } from '../api/suggestions';

const mockFetchSuggestions = vi.fn();

vi.mock('../api/suggestions', () => ({
  fetchSuggestions: (...args: unknown[]) => mockFetchSuggestions(...args),
}));

describe('useSuggestions', () => {
  beforeEach(() => {
    mockFetchSuggestions.mockClear();
  });

  it('returns correct data shape: { items, hasMore, page, limit }', async () => {
    const mockSuggestions: SuggestionDto[] = [
      mockSuggestionDto({
        id: 'test-001',
        product_name: 'Test Product 1',
        sku: 'TEST-001',
      }),
      mockSuggestionDto({
        id: 'test-002',
        product_name: 'Test Product 2',
        sku: 'TEST-002',
      }),
    ];

    const mockResponse: SuggestionsPage = {
      items: mockSuggestions.map(dto => ({
        id: dto.id,
        productId: dto.product_id,
        productName: dto.product_name,
        sku: dto.sku,
        currentPrice: dto.current_price,
        suggestedPrice: dto.suggested_price,
        marketAverage: dto.market_average,
        upliftPercentage: 10,
        status: dto.status,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        decidedAt: dto.decided_at,
        decidedBy: dto.decided_by,
      })),
      hasMore: false,
      page: 1,
      limit: 20,
    };

    mockFetchSuggestions.mockResolvedValue(mockResponse);

    const { result } = renderHookWithQuery(() =>
      useSuggestions({ page: 1, limit: 20, status: 'pending' })
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toBeDefined();
    expect(result.current.data).toHaveProperty('items');
    expect(result.current.data).toHaveProperty('hasMore');
    expect(result.current.data).toHaveProperty('page');
    expect(result.current.data).toHaveProperty('limit');
    expect(Array.isArray(result.current.data?.items)).toBe(true);
    expect(result.current.data?.page).toBe(1);
    expect(result.current.data?.limit).toBe(20);
  });

  it('uses correct query key: suggestionsKeys.list(page, limit, status)', async () => {
    const mockSuggestions: SuggestionDto[] = [mockSuggestionDto()];

    const mockResponse: SuggestionsPage = {
      items: mockSuggestions.map(dto => ({
        id: dto.id,
        productId: dto.product_id,
        productName: dto.product_name,
        sku: dto.sku,
        currentPrice: dto.current_price,
        suggestedPrice: dto.suggested_price,
        marketAverage: dto.market_average,
        upliftPercentage: 10,
        status: dto.status,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        decidedAt: dto.decided_at,
        decidedBy: dto.decided_by,
      })),
      hasMore: false,
      page: 2,
      limit: 50,
    };

    mockFetchSuggestions.mockResolvedValue(mockResponse);

    const { result, queryClient } = renderHookWithQuery(() =>
      useSuggestions({ page: 2, limit: 50, status: 'pending' })
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    const expectedQueryKey = suggestionsKeys.list(2, 50, 'pending');
    const cachedData = queryClient.getQueryData(expectedQueryKey);

    expect(cachedData).toBeDefined();
    expect(cachedData).toEqual(result.current.data);
  });

  it('calls fetchSuggestions with correct parameters', async () => {
    const mockSuggestions: SuggestionDto[] = [
      mockSuggestionDto({ id: 'param-test-001' }),
    ];

    const mockResponse: SuggestionsPage = {
      items: mockSuggestions.map(dto => ({
        id: dto.id,
        productId: dto.product_id,
        productName: dto.product_name,
        sku: dto.sku,
        currentPrice: dto.current_price,
        suggestedPrice: dto.suggested_price,
        marketAverage: dto.market_average,
        upliftPercentage: 10,
        status: dto.status,
        createdAt: dto.created_at,
        updatedAt: dto.updated_at,
        decidedAt: dto.decided_at,
        decidedBy: dto.decided_by,
      })),
      hasMore: false,
      page: 3,
      limit: 25,
    };

    mockFetchSuggestions.mockResolvedValue(mockResponse);

    const { result } = renderHookWithQuery(() =>
      useSuggestions({ page: 3, limit: 25, status: 'pending' })
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockFetchSuggestions).toHaveBeenCalledTimes(1);
    expect(mockFetchSuggestions).toHaveBeenCalledWith({
      data: { page: 3, limit: 25, status: 'pending' },
    });
  });

  it('returns loading state initially', () => {
    mockFetchSuggestions.mockImplementation(() => new Promise(() => {}));

    const { result } = renderHookWithQuery(() =>
      useSuggestions({ page: 1, limit: 20, status: 'pending' })
    );

    expect(result.current.isLoading).toBe(true);
    expect(result.current.isSuccess).toBe(false);
    expect(result.current.isError).toBe(false);
  });

  it('returns error state on failure', async () => {
    mockFetchSuggestions.mockRejectedValue(new Error('Failed to fetch suggestions'));

    const { result } = renderHookWithQuery(() =>
      useSuggestions({ page: 1, limit: 20, status: 'pending' })
    );

    await waitFor(() => expect(result.current.isError).toBe(true));

    expect(result.current.error).toBeDefined();
    expect(result.current.isLoading).toBe(false);
    expect(result.current.isSuccess).toBe(false);
  });
});
