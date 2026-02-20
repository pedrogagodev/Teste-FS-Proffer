import { useQuery } from '@tanstack/react-query'
import { fetchSuggestionsStats } from '../api/suggestions'
import { suggestionsKeys } from '../api/query-keys'

export function useSuggestionsStats() {
  return useQuery({
    queryKey: suggestionsKeys.stats(),
    queryFn: async () => {
      const stats = await fetchSuggestionsStats()
      return stats
    },
    staleTime: 30_000,
  })
}