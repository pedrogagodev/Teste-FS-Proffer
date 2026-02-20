import { ChevronLeft, ChevronRight } from 'lucide-react';

interface ProductPaginationProps {
  currentPage: number;
  pageSize: number;
  currentCount: number;
  hasMore: boolean;
  onPageChange: (page: number) => void;
}

export function ProductPagination({
  currentPage,
  pageSize,
  currentCount,
  hasMore,
  onPageChange,
}: ProductPaginationProps) {
  const startItem = currentCount > 0 ? (currentPage - 1) * pageSize + 1 : 0;
  const endItem = currentCount > 0 ? startItem + currentCount - 1 : 0;

  return (
    <div className="flex items-center justify-between py-4">
      <p className="text-sm text-gray-500">
        Mostrando {startItem}-{endItem}
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => onPageChange(currentPage - 1)}
          disabled={currentPage <= 1}
          className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-200 rounded hover:bg-gray-50 hover:border-gray-300 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <ChevronLeft className="w-4 h-4" />
          Anterior
        </button>
        <button
          type="button"
          onClick={() => onPageChange(currentPage + 1)}
          disabled={!hasMore}
          className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-200 rounded hover:bg-gray-50 hover:border-gray-300 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Próximo
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
