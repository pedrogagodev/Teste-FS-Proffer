export const suggestionsKeys = {
  all: ['suggestions'] as const,
  list: (page: number, limit: number, status: string) =>
    [...suggestionsKeys.all, 'list', { page, limit, status }] as const,
  stats: () => [...suggestionsKeys.all, 'stats'] as const,
};
