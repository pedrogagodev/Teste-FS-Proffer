import { useMutation, useQueryClient } from '@tanstack/react-query';
import { approveSuggestion } from '../api/suggestions';
import { suggestionsKeys } from '../api/query-keys';
import { ApiError } from '../api/client';

export function useApproveSuggestion() {
  const queryClient = useQueryClient();

  return useMutation<{ success: boolean; id: string }, ApiError, string>({
    mutationFn: async (id: string) => {
      return approveSuggestion({ data: { id } });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: suggestionsKeys.all });
    },
  });
}
