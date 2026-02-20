import { useQuery } from '@tanstack/react-query';
import { fetchSuggestions } from '../api/suggestions';
import { suggestionsKeys } from '../api/query-keys';
import type { SuggestionsPage } from '../api/suggestions';

interface UseSuggestionsOptions {
  page: number;
  limit: number;
  status: 'pending';
}

export function useSuggestions({ page, limit, status }: UseSuggestionsOptions) {
  return useQuery<SuggestionsPage, Error>({
    queryKey: suggestionsKeys.list(page, limit, status),
    queryFn: async () => {
      return fetchSuggestions({ data: { page, limit, status } });
    },
  });
}
