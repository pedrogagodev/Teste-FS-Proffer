import { describe, expect, it } from 'vitest';
import { ApiError } from './client';
import {
  validateFetchSuggestionsInput,
  validateApproveSuggestionInput,
} from './suggestions';

describe('validateFetchSuggestionsInput', () => {
  it('caps limit at BACKEND_MAX_LIMIT (200)', () => {
    const input = { page: 1, limit: 500, status: 'pending' as const };
    const result = validateFetchSuggestionsInput(input);

    expect(result.limit).toBe(200);
    expect(result.page).toBe(1);
    expect(result.status).toBe('pending');
  });

  it('defaults page to 1 and limit to 20', () => {
    const input = {};
    const result = validateFetchSuggestionsInput(input);

    expect(result.page).toBe(1);
    expect(result.limit).toBe(20);
    expect(result.status).toBe('pending');
  });

  it('handles negative page numbers by falling back to default', () => {
    const input = { page: -5, limit: 10 };
    const result = validateFetchSuggestionsInput(input);

    expect(result.page).toBe(1);
    expect(result.limit).toBe(10);
  });

  it('handles invalid limit values by falling back to default', () => {
    const input = { page: 1, limit: 'invalid', status: 'pending' };
    const result = validateFetchSuggestionsInput(input);

    expect(result.limit).toBe(20);
    expect(result.page).toBe(1);
  });

  it('preserves valid inputs', () => {
    const input = { page: 5, limit: 50, status: 'pending' as const };
    const result = validateFetchSuggestionsInput(input);

    expect(result.page).toBe(5);
    expect(result.limit).toBe(50);
    expect(result.status).toBe('pending');
  });
});

describe('validateApproveSuggestionInput', () => {
  it('accepts valid ID', () => {
    const input = { id: 'abc-123' };
    const result = validateApproveSuggestionInput(input);

    expect(result.id).toBe('abc-123');
  });

  it('trims whitespace from ID', () => {
    const input = { id: '  abc-123  ' };
    const result = validateApproveSuggestionInput(input);

    expect(result.id).toBe('abc-123');
  });

  it('rejects empty string ID', () => {
    const input = { id: '' };

    expect(() => validateApproveSuggestionInput(input)).toThrow(ApiError);
    expect(() => validateApproveSuggestionInput(input)).toThrow('Suggestion id is required');
  });

  it('rejects whitespace-only ID', () => {
    const input = { id: '   ' };

    expect(() => validateApproveSuggestionInput(input)).toThrow(ApiError);
    expect(() => validateApproveSuggestionInput(input)).toThrow('Suggestion id is required');
  });

  it('rejects missing ID', () => {
    const input = {};

    expect(() => validateApproveSuggestionInput(input)).toThrow(ApiError);
    expect(() => validateApproveSuggestionInput(input)).toThrow('Suggestion id is required');
  });

  it('rejects non-string ID', () => {
    const input = { id: 123 };

    expect(() => validateApproveSuggestionInput(input)).toThrow(ApiError);
    expect(() => validateApproveSuggestionInput(input)).toThrow('Suggestion id is required');
  });
});
