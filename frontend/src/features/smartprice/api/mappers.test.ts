import { describe, expect, it } from 'vitest';
import type { SuggestionDto } from './suggestions.contracts';
import { mapSuggestionDtoToModel } from './mappers';

describe('mapSuggestionDtoToModel', () => {
  const createBaseDto = (): SuggestionDto => ({
    id: 'sugg-001',
    product_id: 'prod-123',
    product_name: 'Test Product',
    sku: 'TST-001',
    current_price: 100,
    suggested_price: 110,
    market_average: 105,
    status: 'pending',
    created_at: '2024-01-15T10:30:00Z',
    updated_at: '2024-01-15T10:30:00Z',
    decided_at: null,
    decided_by: null,
  });

  it('calculates upliftPercentage correctly for positive increase', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 100,
      suggested_price: 110,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(10.0);
  });

  it('calculates upliftPercentage correctly for negative change (price decrease)', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 100,
      suggested_price: 90,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(-10.0);
  });

  it('handles edge case: current_price = 0 returns 0 (not Infinity)', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 0,
      suggested_price: 100,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(0);
    expect(result.upliftPercentage).not.toBe(Infinity);
    expect(result.upliftPercentage).not.toBeNaN();
  });

  it('rounds upliftPercentage to 1 decimal place', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 100,
      suggested_price: 133.333,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(33.3);
    expect(result.upliftPercentage.toString()).toMatch(/^\d+\.\d$/);
  });

  it('rounds upliftPercentage correctly when second decimal is >= 5', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 100,
      suggested_price: 155.55,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(55.6);
  });

  it('rounds upliftPercentage correctly when second decimal is < 5', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 100,
      suggested_price: 122.22,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(22.2);
  });

  it('correctly maps all fields from snake_case DTO to camelCase model', () => {
    const dto: SuggestionDto = {
      id: 'test-id-123',
      product_id: 'product-456',
      product_name: 'Amazing Product',
      sku: 'SKU-789',
      current_price: 50,
      suggested_price: 60,
      market_average: 55,
      status: 'approved',
      created_at: '2024-06-20T14:00:00Z',
      updated_at: '2024-06-21T09:30:00Z',
      decided_at: '2024-06-21T10:00:00Z',
      decided_by: 'admin@example.com',
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.id).toBe('test-id-123');
    expect(result.productId).toBe('product-456');
    expect(result.productName).toBe('Amazing Product');
    expect(result.sku).toBe('SKU-789');
    expect(result.currentPrice).toBe(50);
    expect(result.suggestedPrice).toBe(60);
    expect(result.marketAverage).toBe(55);
    expect(result.status).toBe('approved');
    expect(result.createdAt).toBe('2024-06-20T14:00:00Z');
    expect(result.updatedAt).toBe('2024-06-21T09:30:00Z');
    expect(result.decidedAt).toBe('2024-06-21T10:00:00Z');
    expect(result.decidedBy).toBe('admin@example.com');
  });

  it('correctly maps null values for optional fields', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      status: 'pending',
      decided_at: null,
      decided_by: null,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.status).toBe('pending');
    expect(result.decidedAt).toBeNull();
    expect(result.decidedBy).toBeNull();
  });

  it('handles zero uplift (same price)', () => {
    const dto: SuggestionDto = {
      ...createBaseDto(),
      current_price: 100,
      suggested_price: 100,
    };

    const result = mapSuggestionDtoToModel(dto);

    expect(result.upliftPercentage).toBe(0);
  });

});
