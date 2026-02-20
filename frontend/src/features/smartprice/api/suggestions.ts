import { createServerFn } from '@tanstack/react-start';
import type { PricingStats, Product, ProductFilter } from '../types';
import { ApiError, apiFetch } from './client';
import { mapSuggestionDtoToModel } from './mappers';
import type { Suggestion } from './mappers';
import type {
  ApproveSuggestionResponseDto,
  ListSuggestionsResponseDto,
} from './suggestions.contracts';

const BACKEND_MAX_LIMIT = 200;

export interface FetchSuggestionsInput {
  page: number;
  limit: number;
  status: 'pending';
}

export interface SuggestionsPage {
  items: ReturnType<typeof mapSuggestionDtoToModel>[];
  hasMore: boolean;
  page: number;
  limit: number;
}

export interface ApproveSuggestionInput {
  id: string;
}

export interface ApproveSuggestionResponse {
  success: boolean;
  id: string;
}

interface LegacySuggestionsResponse {
  products: Product[];
  stats: PricingStats;
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function parsePositiveInteger(value: unknown, fallback: number): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return fallback;
  }

  return Math.max(1, Math.floor(value));
}

export function validateFetchSuggestionsInput(input: unknown): FetchSuggestionsInput {
  const page = isObject(input) ? parsePositiveInteger(input.page, 1) : 1;
  const requestedLimit = isObject(input) ? parsePositiveInteger(input.limit, 20) : 20;
  const status = isObject(input) && input.status === 'pending' ? 'pending' : 'pending';

  return {
    page,
    limit: Math.min(requestedLimit, BACKEND_MAX_LIMIT),
    status,
  };
}

export function validateApproveSuggestionInput(input: unknown): ApproveSuggestionInput {
  if (isObject(input) && typeof input.id === 'string' && input.id.trim().length > 0) {
    return { id: input.id.trim() };
  }

  throw new ApiError(400, 'Suggestion id is required');
}

function normalizeApiError(error: unknown, message: string): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  if (error instanceof Error) {
    return new ApiError(500, `${message}: ${error.message}`);
  }

  return new ApiError(500, message, error);
}

function buildSuggestionsEndpoint(status: 'pending', limit: number, offset: number): string {
  const params = new URLSearchParams({
    status,
    limit: String(limit),
    offset: String(offset),
  });

  return `/suggestions?${params.toString()}`;
}

function mapSuggestionToProduct(suggestion: Suggestion): Product {
  return {
    id: suggestion.id,
    name: suggestion.productName,
    sku: suggestion.sku,
    icon: suggestion.productName.slice(0, 1).toUpperCase() || 'P',
    iconColor: 'bg-green-100 text-green-700',
    currentPrice: suggestion.currentPrice,
    suggestedPrice: suggestion.suggestedPrice,
    upliftPercentage: suggestion.upliftPercentage,
  };
}

function buildLegacyStats(products: Product[]): PricingStats {
  return {
    itemsForReview: products.length,
    potentialUplift: 0,
  };
}

function validateLegacyFilterInput(input: unknown): { filter: ProductFilter } {
  if (!isObject(input)) {
    return { filter: {} };
  }

  const filter = isObject(input.filter) ? input.filter : {};
  const search = typeof filter.search === 'string' ? filter.search : undefined;
  const sortBy =
    filter.sortBy === 'name' ||
    filter.sortBy === 'currentPrice' ||
    filter.sortBy === 'suggestedPrice' ||
    filter.sortBy === 'uplift'
      ? filter.sortBy
      : undefined;
  const sortOrder = filter.sortOrder === 'desc' ? 'desc' : 'asc';

  return {
    filter: {
      search,
      sortBy,
      sortOrder,
    },
  };
}

function applyLegacyProductFilters(products: Product[], filter: ProductFilter): Product[] {
  const normalizedSearch = filter.search?.trim().toLowerCase();

  let filtered = products;
  if (normalizedSearch) {
    filtered = filtered.filter(
      product =>
        product.name.toLowerCase().includes(normalizedSearch) ||
        product.sku.toLowerCase().includes(normalizedSearch),
    );
  }

  if (!filter.sortBy) {
    return filtered;
  }

  const sorted = [...filtered];
  sorted.sort((a, b) => {
    let comparison = 0;

    switch (filter.sortBy) {
      case 'name':
        comparison = a.name.localeCompare(b.name);
        break;
      case 'currentPrice':
        comparison = a.currentPrice - b.currentPrice;
        break;
      case 'suggestedPrice':
        comparison = a.suggestedPrice - b.suggestedPrice;
        break;
      case 'uplift':
        comparison = a.upliftPercentage - b.upliftPercentage;
        break;
    }

    return filter.sortOrder === 'desc' ? -comparison : comparison;
  });

  return sorted;
}

export const fetchSuggestions = createServerFn({ method: 'GET' })
  .inputValidator(validateFetchSuggestionsInput)
  .handler(async ({ data }): Promise<SuggestionsPage> => {
    const { page, limit, status } = data;
    const safeLimit = Math.min(Math.max(limit, 1), BACKEND_MAX_LIMIT);
    const probeLimit = Math.min(safeLimit + 1, BACKEND_MAX_LIMIT);
    const offset = (page - 1) * safeLimit;

    try {
      const suggestionsDto = await apiFetch<ListSuggestionsResponseDto>(
        buildSuggestionsEndpoint(status, probeLimit, offset),
      );

      const mappedItems = suggestionsDto.map(mapSuggestionDtoToModel);

      if (safeLimit < BACKEND_MAX_LIMIT) {
        return {
          items: mappedItems.slice(0, safeLimit),
          hasMore: mappedItems.length > safeLimit,
          page,
          limit: safeLimit,
        };
      }

      if (mappedItems.length < BACKEND_MAX_LIMIT) {
        return {
          items: mappedItems,
          hasMore: false,
          page,
          limit: safeLimit,
        };
      }

      const nextPageProbe = await apiFetch<ListSuggestionsResponseDto>(
        buildSuggestionsEndpoint(status, 1, offset + BACKEND_MAX_LIMIT),
      );

      return {
        items: mappedItems,
        hasMore: nextPageProbe.length === 1,
        page,
        limit: safeLimit,
      };
    } catch (error) {
      throw normalizeApiError(error, 'Failed to fetch suggestions');
    }
  });

export const approveSuggestion = createServerFn({ method: 'POST' })
  .inputValidator(validateApproveSuggestionInput)
  .handler(async ({ data }): Promise<ApproveSuggestionResponse> => {
    try {
      const response = await apiFetch<ApproveSuggestionResponseDto>(
        `/suggestions/${encodeURIComponent(data.id)}/approve`,
        { method: 'POST' },
      );

      if (response.status !== 'approved') {
        throw new ApiError(409, response.message, response);
      }

      return {
        success: true,
        id: response.id,
      };
    } catch (error) {
      throw normalizeApiError(error, `Failed to approve suggestion ${data.id}`);
    }
  });

export const getSuggestions = createServerFn({ method: 'GET' }).handler(
  async (): Promise<LegacySuggestionsResponse> => {
    const page = await fetchSuggestions({
      data: {
        page: 1,
        limit: BACKEND_MAX_LIMIT,
        status: 'pending',
      },
    });

    const products = page.items.map(mapSuggestionToProduct);

    return {
      products,
      stats: buildLegacyStats(products),
    };
  },
);

export const getFilteredSuggestions = createServerFn({ method: 'POST' })
  .inputValidator(validateLegacyFilterInput)
  .handler(async ({ data }): Promise<LegacySuggestionsResponse> => {
    const page = await fetchSuggestions({
      data: {
        page: 1,
        limit: BACKEND_MAX_LIMIT,
        status: 'pending',
      },
    });

    const products = applyLegacyProductFilters(
      page.items.map(mapSuggestionToProduct),
      data.filter,
    );

    return {
      products,
      stats: buildLegacyStats(products),
    };
  });

export interface SuggestionsStats {
  totalPending: number;
  status: string;
}

export const fetchSuggestionsStats = createServerFn({ method: 'GET' })
  .handler(async (): Promise<SuggestionsStats> => {
    try {
      const stats = await apiFetch<{ total_pending: number; status: string }>('/suggestions/stats');
      return {
        totalPending: stats.total_pending,
        status: stats.status,
      };
    } catch (error) {
      throw normalizeApiError(error, 'Failed to fetch suggestions stats');
    }
  });
