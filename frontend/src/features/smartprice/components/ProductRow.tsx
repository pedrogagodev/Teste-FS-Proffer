import { Pill, Tablet, FlaskConical, Beaker, type LucideIcon } from 'lucide-react';
import type { Product } from '../types';

const iconMap: Record<string, LucideIcon> = {
  Pill,
  Tablet,
  FlaskConical,
  Beaker,
};

interface ProductRowProps {
  product: Product;
  onApprove: (id: string) => void;
  isApproving?: boolean;
}

export function ProductRow({ product, onApprove, isApproving = false }: ProductRowProps) {
  const IconComponent = iconMap[product.icon] || Pill;

  const handleApprove = () => {
    if (isApproving) return;
    onApprove(product.id);
  };

  const formatPrice = (price: number) => {
    return new Intl.NumberFormat('pt-BR', {
      style: 'currency',
      currency: 'BRL',
    }).format(price);
  };

  return (
    <div className="group bg-white rounded-xl shadow-sm hover:shadow-md transition-all duration-200 border border-gray-100 p-4">
      <div className="grid grid-cols-12 gap-4 items-center">
        <div className="col-span-12 md:col-span-6">
          <div className="flex items-center gap-3">
            <div
              className={`w-12 h-12 rounded-lg flex items-center justify-center ${product.iconColor}`}
            >
              <IconComponent size={24} />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">{product.name}</p>
              <p className="text-xs text-gray-500">SKU: {product.sku}</p>
            </div>
          </div>
        </div>

        <div className="col-span-6 md:col-span-2 text-left md:text-right">
          <span className="md:hidden text-xs text-gray-400 uppercase tracking-wider block mb-1">
            Preço Atual
          </span>
          <span className="text-sm text-gray-600">
            {formatPrice(product.currentPrice)}
          </span>
        </div>

        <div className="col-span-6 md:col-span-2 text-right">
          <span className="md:hidden text-xs text-gray-400 uppercase tracking-wider block mb-1">
            Preço Sugerido
          </span>
          <div className="flex flex-col items-end">
            <span className="text-lg font-medium text-[#82cb15]">
              {formatPrice(product.suggestedPrice)}
            </span>
            <span className="text-[10px] font-medium text-[#82cb15] bg-[#82cb15]/10 px-1.5 py-0.5 rounded mt-0.5">
              +{product.upliftPercentage}%
            </span>
          </div>
        </div>

        <div className="col-span-12 md:col-span-2 flex justify-start md:justify-end mt-3 md:mt-0">
          <button
            type="button"
            onClick={handleApprove}
            disabled={isApproving}
            className="px-6 py-2 bg-[#82cb15] text-white text-sm font-medium rounded shadow-sm hover:bg-[#6da812] hover:shadow transition-all disabled:opacity-60 disabled:cursor-not-allowed inline-flex items-center gap-2"
          >
            {isApproving ? (
              <>
                <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Processando...
              </>
            ) : (
              'Aprovar'
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
