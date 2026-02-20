export type SuggestionStatus = 'pending' | 'approved' | 'rejected';

export interface SuggestionDto {
  id: string;
  product_id: string;
  product_name: string;
  sku: string;
  current_price: number;
  suggested_price: number;
  market_average: number;
  status: SuggestionStatus;
  created_at: string;
  updated_at: string;
  decided_at: string | null;
  decided_by: string | null;
}

export interface ListSuggestionsResponseDto extends Array<SuggestionDto> {}

export interface ApproveSuggestionResponseDto {
  id: string;
  status: SuggestionStatus;
  message: string;
}
