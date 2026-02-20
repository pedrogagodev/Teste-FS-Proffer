import type { SuggestionDto } from '@/features/smartprice/api/suggestions.contracts'
import type { Product } from '@/features/smartprice/types'

function generateUuid(): string {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    const v = c === 'x' ? r : (r & 0x3) | 0x8
    return v.toString(16)
  })
}

function createTimestamp(): string {
  return new Date().toISOString()
}

export function mockSuggestionDto(overrides: Partial<SuggestionDto> = {}): SuggestionDto {
  const id = generateUuid()
  const productId = generateUuid()
  const currentPrice = 100.00
  const suggestedPrice = 110.00

  return {
    id,
    product_id: productId,
    product_name: 'Test Product',
    sku: 'TEST-001',
    current_price: currentPrice,
    suggested_price: suggestedPrice,
    market_average: 115.00,
    status: 'pending',
    created_at: createTimestamp(),
    updated_at: createTimestamp(),
    decided_at: null,
    decided_by: null,
    ...overrides,
  }
}

export function mockProduct(overrides: Partial<Product> = {}): Product {
  const id = generateUuid()
  const currentPrice = 100.00
  const suggestedPrice = 110.00
  const upliftPercentage = ((suggestedPrice - currentPrice) / currentPrice) * 100

  return {
    id,
    name: 'Test Product',
    sku: 'TEST-001',
    icon: 'Pill',
    iconColor: 'emerald',
    currentPrice,
    suggestedPrice,
    upliftPercentage: Math.round(upliftPercentage * 100) / 100,
    ...overrides,
  }
}
