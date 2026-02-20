import type { SuggestionDto, SuggestionStatus } from './suggestions.contracts';

export interface Suggestion {
  id: string;
  productId: string;
  productName: string;
  sku: string;
  currentPrice: number;
  suggestedPrice: number;
  marketAverage: number;
  upliftPercentage: number;
  status: SuggestionStatus;
  createdAt: string;
  updatedAt: string;
  decidedAt: string | null;
  decidedBy: string | null;
}

export function mapSuggestionDtoToModel(dto: SuggestionDto): Suggestion {
  const upliftPercentage =
    dto.current_price > 0
      ? ((dto.suggested_price - dto.current_price) / dto.current_price) * 100
      : 0;

  return {
    id: dto.id,
    productId: dto.product_id,
    productName: dto.product_name,
    sku: dto.sku,
    currentPrice: dto.current_price,
    suggestedPrice: dto.suggested_price,
    marketAverage: dto.market_average,
    upliftPercentage: Number(upliftPercentage.toFixed(1)),
    status: dto.status,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    decidedAt: dto.decided_at,
    decidedBy: dto.decided_by,
  };
}
