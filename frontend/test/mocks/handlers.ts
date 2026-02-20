import { http, HttpResponse } from 'msw'
import type { ApproveSuggestionResponseDto, SuggestionDto } from '@/features/smartprice/api/suggestions.contracts'
import { mockSuggestionDto } from '../factories'

const API_BASE_URL = 'http://localhost:8000/api'

export const handlers = [
  http.get(`${API_BASE_URL}/suggestions`, () => {
    const mockSuggestions: SuggestionDto[] = [
      mockSuggestionDto({
        id: '550e8400-e29b-41d4-a716-446655440000',
        product_id: '550e8400-e29b-41d4-a716-446655440001',
        product_name: 'Paracetamol 500mg',
        sku: 'MED-001',
        current_price: 15.50,
        suggested_price: 17.25,
        market_average: 18.50,
        status: 'pending',
      }),
      mockSuggestionDto({
        id: '550e8400-e29b-41d4-a716-446655440002',
        product_id: '550e8400-e29b-41d4-a716-446655440003',
        product_name: 'Ibuprofen 400mg',
        sku: 'MED-002',
        current_price: 22.00,
        suggested_price: 24.50,
        market_average: 25.00,
        status: 'pending',
      }),
    ]

    return HttpResponse.json(mockSuggestions)
  }),

  http.post(`${API_BASE_URL}/suggestions/:id/approve`, ({ params }) => {
    const { id } = params

    const response: ApproveSuggestionResponseDto = {
      id: id as string,
      status: 'approved',
      message: 'Suggestion approved successfully',
    }

    return HttpResponse.json(response)
  }),
]
