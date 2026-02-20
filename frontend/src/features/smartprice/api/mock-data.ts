import type { Product, PricingStats } from '../types';

export const mockProducts: Product[] = [
  {
    id: '1',
    name: 'Amoxicillin 500mg',
    sku: 'AMX-500-24',
    icon: 'Pill',
    iconColor: 'bg-orange-100 text-orange-600',
    currentPrice: 24.50,
    suggestedPrice: 28.90,
    upliftPercentage: 18,
  },
  {
    id: '2',
    name: 'Vitamin C Complex',
    sku: 'VTC-CPL-100',
    icon: 'Tablet',
    iconColor: 'bg-yellow-100 text-yellow-600',
    currentPrice: 45.00,
    suggestedPrice: 49.50,
    upliftPercentage: 10,
  },
  {
    id: '3',
    name: 'Ibuprofen Ultra',
    sku: 'IBU-ULT-20',
    icon: 'FlaskConical',
    iconColor: 'bg-green-100 text-green-600',
    currentPrice: 18.20,
    suggestedPrice: 19.90,
    upliftPercentage: 9,
  },
  {
    id: '4',
    name: 'Histamine Block',
    sku: 'HST-BLK-12',
    icon: 'Beaker',
    iconColor: 'bg-blue-100 text-blue-600',
    currentPrice: 32.10,
    suggestedPrice: 34.50,
    upliftPercentage: 7.5,
  },
];

export const mockStats: PricingStats = {
  itemsForReview: 24,
  potentialUplift: 12.4,
};
