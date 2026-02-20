export interface Product {
  id: string;
  name: string;
  sku: string;
  icon: string;
  iconColor: string;
  currentPrice: number;
  suggestedPrice: number;
  upliftPercentage: number;
}

export interface PricingStats {
  itemsForReview: number;
  potentialUplift: number;
}

export interface ProductFilter {
  search?: string;
  sortBy?: 'name' | 'currentPrice' | 'suggestedPrice' | 'uplift';
  sortOrder?: 'asc' | 'desc';
}

export interface PaginationInfo {
  currentPage: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}
