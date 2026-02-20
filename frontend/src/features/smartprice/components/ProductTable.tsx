import { ProductRow } from './ProductRow';
import type { Product } from '../types';

interface ProductTableProps {
  products: Product[];
  onApprove: (id: string) => void;
  approvingIds?: string[];
}

export function ProductTable({ products, onApprove, approvingIds = [] }: ProductTableProps) {
  return (
    <div className="space-y-3">
      <div className="hidden md:grid grid-cols-12 gap-4 px-4">
        <div className="col-span-6">
          <span className="text-xs font-medium text-gray-400 uppercase tracking-wider">
            Produto
          </span>
        </div>
        <div className="col-span-2 text-right">
          <span className="text-xs font-medium text-gray-400 uppercase tracking-wider">
            Preço Atual
          </span>
        </div>
        <div className="col-span-2 text-right">
          <span className="text-xs font-medium text-gray-400 uppercase tracking-wider">
            Preço Sugerido
          </span>
        </div>
        <div className="col-span-2">
          <span className="text-xs font-medium text-gray-400 uppercase tracking-wider">
            Ação
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {products.map(product => (
          <ProductRow
            key={product.id}
            product={product}
            onApprove={onApprove}
            isApproving={approvingIds.includes(product.id)}
          />
        ))}
      </div>
    </div>
  );
}
