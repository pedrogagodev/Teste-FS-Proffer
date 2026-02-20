import { useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { useCallback, useMemo, useState } from 'react'
import { AlertCircle } from 'lucide-react'
import { PricingReviewHeader } from '#/features/smartprice/components/PricingReviewHeader'
import { StatsCard } from '#/features/smartprice/components/StatsCard'
import { ProductTable } from '#/features/smartprice/components/ProductTable'
import { ProductTableSkeleton } from '#/features/smartprice/components/ProductTableSkeleton'
import { EmptyState } from '#/features/smartprice/components/EmptyState'
import { ProductPagination } from '#/features/smartprice/components/ProductPagination'
import { ApiError } from '#/features/smartprice/api/client'
import { suggestionsKeys } from '#/features/smartprice/api/query-keys'
import { useApproveSuggestion } from '#/features/smartprice/hooks/use-approve-suggestion'
import { useSuggestions } from '#/features/smartprice/hooks/use-suggestions'
import { useSuggestionsStats } from '#/features/smartprice/hooks/use-suggestions-stats'
import { fetchSuggestions, fetchSuggestionsStats } from '#/features/smartprice/api/suggestions'
import type { Product } from '#/features/smartprice/types'

type SmartPriceSearch = {
  page?: number
  limit?: number
}

function toPositiveInt(value: unknown, fallback: number): number {
  const num = Number(value)
  return Number.isFinite(num) && num > 0 ? Math.floor(num) : fallback
}

export const Route = createFileRoute('/')({
  validateSearch: (search: Record<string, unknown>): SmartPriceSearch => ({
    page: search.page !== undefined ? toPositiveInt(search.page, 1) : undefined,
    limit: search.limit !== undefined ? toPositiveInt(search.limit, 20) : undefined,
  }),
  loaderDeps: ({ search }) => ({
    page: search.page,
    limit: search.limit,
  }),
  loader: async ({ deps: { page, limit }, context }) => {
    const safePage = page ?? 1
    const safeLimit = limit ?? 20
    
    const suggestions = await fetchSuggestions({
      data: { page: safePage, limit: safeLimit, status: 'pending' }
    })
    
    const stats = await fetchSuggestionsStats()
    
    context.queryClient.setQueryData(
      suggestionsKeys.list(safePage, safeLimit, 'pending'),
      suggestions
    )
    context.queryClient.setQueryData(
      suggestionsKeys.stats(),
      stats
    )
    
    return { suggestions, stats }
  },
  component: SmartPricePage,
})

function SmartPricePage() {
  const queryClient = useQueryClient()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const [approvalFeedback, setApprovalFeedback] = useState<string | null>(null)

  const page = search.page ?? 1
  const limit = search.limit ?? 20

  const { data, isLoading, error } = useSuggestions({
    page,
    limit,
    status: 'pending',
  })
  const { data: statsData } = useSuggestionsStats()
  const approveMutation = useApproveSuggestion()

  const products = useMemo<Product[]>(() => {
    return (data?.items ?? []).map(suggestion => ({
      id: suggestion.id,
      name: suggestion.productName,
      sku: suggestion.sku,
      icon: suggestion.productName.slice(0, 1).toUpperCase() || 'P',
      iconColor: 'bg-green-100 text-green-700',
      currentPrice: suggestion.currentPrice,
      suggestedPrice: suggestion.suggestedPrice,
      upliftPercentage: suggestion.upliftPercentage,
    }))
  }, [data?.items])

  const itensParaRevisao = statsData?.totalPending ?? 0

  const handlePageChange = useCallback(
    (newPage: number) => {
      if (newPage < 1 || newPage === page) {
        return
      }

      setApprovalFeedback(null)
      navigate({
        search: previous => ({
          ...previous,
          page: newPage,
          limit,
        }),
      })
    },
    [limit, navigate, page],
  )

  const handleApprove = useCallback(
    async (id: string) => {
      setApprovalFeedback(null)

      try {
        await approveMutation.mutateAsync(id)
      } catch (err) {
        if (err instanceof ApiError) {
          switch (err.status) {
            case 401:
              setApprovalFeedback('Falha de autenticação. Verifique a configuração da API key e tente novamente.')
              return
            case 404:
              setApprovalFeedback('Esta sugestão não está mais disponível. Atualizando a lista...')
              await queryClient.invalidateQueries({
                queryKey: suggestionsKeys.list(page, limit, 'pending'),
              })
              return
            case 409:
              setApprovalFeedback('Esta sugestão já foi processada. Atualizando a lista...')
              await queryClient.invalidateQueries({
                queryKey: suggestionsKeys.list(page, limit, 'pending'),
              })
              return
            default:
              if (err.status >= 500) {
                setApprovalFeedback('Erro no servidor ao aprovar sugestão. Por favor, tente novamente em um momento.')
                return
              }
          }
        }

        setApprovalFeedback('Falha ao aprovar sugestão. Por favor, tente novamente.')
      }
    },
    [approveMutation, limit, page, queryClient],
  )

  return (
    <div className="min-h-screen bg-[#f7f8f6] font-display">
      <div className="max-w-7xl mx-auto px-6 sm:px-8 lg:px-12 py-12">
        <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-6 mb-8">
          <PricingReviewHeader
            title="Revisão de Preços: Q3 PharmaFlow"
            badgeText="Pendente de Revisão"
            subtitle="Sugestões calculadas automaticamente com base na média de mercado (últimas 24h) aplicando regras de negócio de competitividade."
          />

          <div className="flex flex-col sm:flex-row gap-4">
            <StatsCard
              label="Itens para Revisão"
              value={itensParaRevisao.toString()}
            />
          </div>
        </div>

        {approvalFeedback && (
          <div className="mb-6 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {approvalFeedback}
          </div>
        )}

        <div className="overflow-x-auto">
          {isLoading ? (
            <ProductTableSkeleton />
          ) : error ? (
            <div className="flex items-center justify-center py-12">
              <div className="flex items-center gap-2 text-red-600">
                <AlertCircle className="w-5 h-5" />
                <span>{error.message || 'Erro ao carregar sugestões. Por favor, tente novamente.'}</span>
              </div>
            </div>
          ) : products.length === 0 ? (
            <EmptyState
              title="Nenhum produto encontrado"
              description="Não há sugestões de preço pendentes no momento. Todas as sugestões foram revisadas."
            />
          )           : (
            <ProductTable
              products={products}
              onApprove={handleApprove}
              approvingIds={approveMutation.isPending && approveMutation.variables ? [approveMutation.variables] : []}
            />
          )}
        </div>

        {!isLoading && !error && products.length > 0 && (
          <ProductPagination
            currentPage={data?.page ?? page}
            pageSize={data?.limit ?? limit}
            currentCount={products.length}
            hasMore={data?.hasMore ?? false}
            onPageChange={handlePageChange}
          />
        )}
      </div>
    </div>
  )
}
