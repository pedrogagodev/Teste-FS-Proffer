# SmartPrice Engine — Arquitetura TLDR (Estado Atual)

> Documento executivo sobre a arquitetura em execução hoje e o caminho de evolução para o desenho GCP alvo.

## TL;DR Executivo

O sistema já opera com os mesmos princípios centrais do plano arquitetural: ingestão assíncrona, processamento desacoplado e regras de negócio consistentes entre backend e frontend.

- **Ingestão/API**: FastAPI em container, `POST /prices/ingest` retorna `202` quando publica no broker e `503` quando o broker está indisponível.
- **Mensageria**: Redis Streams com consumer groups, ACK, retry com tentativas limitadas e DLQ (`ingestion-events-dlq`).
- **Processamento**: worker dedicado para persistir preços, calcular média de mercado (janela de 24h) e gerar sugestões.
- **Dados**: PostgreSQL 16 em nó único para o runtime atual, com migração de particionamento já preparada (`004_partition_competitor_prices.py`).
- **Frontend**: TanStack Start + TanStack Query + Server Functions, consumindo backend sem expor API key no browser.
- **Evolução para GCP**: os próximos passos (Cloud SQL HA, Pub/Sub ou Memorystore gerenciado, balanceamento, CI/CD e observabilidade) são incrementais e preservam os contratos atuais.

---

## 1. Visão Geral da Arquitetura Implementada

```mermaid
flowchart LR
    subgraph Dev[Docker Compose (Local/Dev)]
        FE[Frontend :3000<br/>TanStack Start]
        API[FastAPI API :8000<br/>/prices/ingest<br/>/suggestions]
        REDIS[(Redis Streams :6379<br/>Broker + Cache<br/>ingestion-events<br/>ingestion-events-dlq)]
        WORKER[PriceIngestionWorker<br/>XREADGROUP<br/>Retry + DLQ]
        PG[(PostgreSQL 16 :5432<br/>products<br/>competitor_prices<br/>price_suggestions)]
    end

    FE --> API
    API -->|XADD| REDIS
    REDIS -->|Consumer Group| WORKER
    WORKER -->|Write| PG
    API -->|Read/Write| PG
    FE -->|Read suggestions| API
```

---

## 2. Backend — Detalhes da Implementação

### 2.1 Estrutura em Camadas (Clean Architecture)

```text
backend/
├── app/
│   ├── domain/                    # Entidades e regras puras
│   │   ├── entities.py
│   │   ├── pricing_rules.py
│   │   ├── enums.py
│   │   └── interfaces.py
│   ├── application/               # Casos de uso e contratos de mensagem
│   │   ├── ingestion_service.py
│   │   ├── ingestion_processing_service.py
│   │   ├── pricing_engine.py
│   │   ├── suggestion_service.py
│   │   ├── product_service.py
│   │   ├── dtos.py
│   │   └── message_contracts.py
│   ├── infra/                     # Banco, mensageria, config, logging
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── repositories.py
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── messaging/
│   │   │   ├── base.py
│   │   │   └── redis_streams.py
│   │   └── security/
│   ├── presentation/              # FastAPI app, rotas e DI
│   │   ├── app.py
│   │   ├── app_worker.py
│   │   ├── routes/
│   │   │   ├── ingest.py
│   │   │   ├── suggestions.py
│   │   │   ├── products.py
│   │   │   └── health.py
│   │   ├── schemas/
│   │   ├── dependencies.py
│   │   └── run_worker.py
│   └── workers/
│       ├── price_ingestion_worker.py
│       └── health.py
└── alembic/
    └── versions/
        ├── 001_initial_schema.py
        ├── 002_add_concurrency_constraints.py
        ├── 003_add_updated_at_to_suggestions.py
        └── 004_partition_competitor_prices.py
```

### 2.2 Fluxo de Ingestão de Preços (Assíncrono)

```mermaid
sequenceDiagram
    participant C as Coletor (HTTP)
    participant A as API FastAPI (/prices/ingest)
    participant R as Redis Streams (ingestion-events)
    participant W as Worker
    participant P as PostgreSQL

    C->>A: POST batch (1..500 itens)
    A->>A: Valida payload (Pydantic)
    A->>R: XADD mensagem
    A-->>C: 202 Accepted

    R->>W: XREADGROUP
    W->>P: Bulk INSERT competitor_prices
    W->>P: Calcula média (janela 24h)
    W->>P: Gera/atualiza sugestões
    W->>R: XACK
```

### 2.3 Mensageria — Decisão Atual e Caminho de Evolução

- **Decisão atual**: Redis Streams cobre o cenário de execução local e validação de throughput com baixa sobrecarga operacional no contexto atual.
- **Tradeoff aceito**: em troca de simplicidade de stack no runtime atual, algumas capacidades gerenciadas do Pub/Sub (ex.: gestão totalmente serverless de escala e operação) ficam para a etapa de infraestrutura GCP.
- **Impacto prático**: para o volume validado no projeto, o comportamento essencial já está presente: consumer groups, ACK, retry, DLQ, retenção configurável e health check do worker.
- **Evolução planejada**: a abstração `MessagePublisher`/`MessageConsumer` mantém a migração para Pub/Sub como mudança de adapter, sem alterar contrato de negócio.

---

## 3. Frontend — Detalhes da Implementação

### 3.1 Stack Tecnológico (Atual)

- TanStack Start (React Router + Server Functions)
- TanStack Query v5
- React 19 + TypeScript 5.7
- Tailwind CSS v4 + shadcn/ui
- Biome (lint/format) + Vitest

### 3.2 Estrutura (Feature-First / bulletproof-react)

```text
frontend/src/
├── routes/
│   ├── __root.tsx
│   └── index.tsx
├── features/smartprice/
│   ├── api/
│   │   ├── client.ts
│   │   ├── suggestions.ts
│   │   ├── query-keys.ts
│   │   ├── mappers.ts
│   │   └── suggestions.contracts.ts
│   ├── components/
│   │   ├── ProductTable.tsx
│   │   ├── ProductRow.tsx
│   │   ├── ProductTableSkeleton.tsx
│   │   ├── ProductPagination.tsx
│   │   ├── StatsCard.tsx
│   │   ├── PricingReviewHeader.tsx
│   │   └── EmptyState.tsx
│   ├── hooks/
│   │   ├── use-suggestions.ts
│   │   └── use-approve-suggestion.ts
│   └── types/
│       └── index.ts
├── components/ui/
└── integrations/tanstack-query/
```

### 3.3 Comunicação Front-Backend

```typescript
// frontend/src/features/smartprice/api/suggestions.ts
export const fetchSuggestions = createServerFn({ method: 'GET' })
  .inputValidator(validateFetchSuggestionsInput)
  .handler(async ({ data }): Promise<SuggestionsPage> => {
    const suggestionsDto = await apiFetch<ListSuggestionsResponseDto>(
      `/suggestions?status=${data.status}&limit=${data.limit}&offset=${data.offset}`,
    )

    return {
      items: suggestionsDto.map(mapSuggestionDtoToModel),
      // ...
    }
  })
```

- **Segurança**: API key permanece no servidor (Server Functions), não no client.
- **Consistência de tipos**: contrato tipado ponta a ponta entre resposta HTTP e modelo da UI.
- **Eficiência de leitura**: TanStack Query gerencia cache, invalidação e estado de carregamento.

---

## 4. Plano GCP x Implementação Atual (por Decisão)

### 4.1 Ingestão e Processamento

- **Plano alvo**: Cloud Run + Pub/Sub + workers autoescaláveis por backlog.
- **Execução atual**: FastAPI + Redis Streams + worker Python em consumer group.
- **Leitura de tradeoff**: o desenho atual prioriza previsibilidade e rapidez de iteração no ambiente de desenvolvimento, preservando o padrão assíncrono que importa para escala futura.

### 4.2 Persistência de Dados

- **Plano alvo**: Cloud SQL com HA e read replica.
- **Execução atual**: PostgreSQL 16 single node.
- **Leitura de tradeoff**: a topologia atual reduz custo e complexidade de operação local, enquanto mantém compatibilidade direta com evolução para HA/replicação quando o foco for produção GCP.

### 4.3 Particionamento e Performance

- **Plano alvo**: particionamento mensal de `competitor_prices` ativo.
- **Execução atual**: migração já existe como ponto de ativação (`004_partition_competitor_prices.py`).
- **Leitura de tradeoff**: o particionamento fica como alavanca de escala acionável quando o crescimento de volume justificar o ganho operacional.

### 4.4 Cache e Analytics

- **Plano alvo**: Memorystore para cache operacional e BigQuery para analytics/histórico avançado.
- **Execução atual**: Redis já cumpre papel de broker e cache; camada de analytics dedicada ainda não foi ativada.
- **Leitura de tradeoff**: concentrar em Redis reduz superfície operacional no estágio atual; separar analytics em BigQuery entra como evolução quando houver demanda analítica contínua além do fluxo transacional.

### 4.5 Plataforma Operacional

- **Plano alvo**: Cloud Load Balancing + Cloud Build/CI-CD + observabilidade centralizada.
- **Execução atual**: orquestração local via Docker Compose e runbook operacional no repositório.
- **Leitura de tradeoff**: para o estágio atual do projeto, manter pipeline e plataforma mais enxutos acelera validação funcional; a adoção GCP de ponta a ponta permanece direta por aderência dos contratos de aplicação.

---

## 5. Capacidades Atuais e Evolução para Produção GCP

### 5.1 Capacidades já consolidadas

1. **Ingestão assíncrona com contrato estável**
   - API responde `202 Accepted` quando o evento entra no broker.
   - Em indisponibilidade do broker, responde `503` para preservar consistência operacional.
   - Processamento desacoplado do tempo de resposta HTTP.

2. **Resiliência de fila e worker**
   - Retry com teto de tentativas.
   - DLQ para mensagens não processáveis após retries.
   - Health endpoint dedicado para worker (`/health/worker`).

3. **Regras de negócio de pricing aplicadas no backend**
   - Média de mercado por janela deslizante de 24h.
   - Guardrail mínimo em `custo + 5%`.
   - Sugestão padrão em `média - 10%`.

4. **Experiência funcional no frontend**
   - Lista de sugestões pendentes, paginação e estados de loading.
   - Fluxo de aprovação/rejeição com atualização da UI.
   - Tratamento de erro e cache de dados com TanStack Query.

### 5.2 Evolução planejada para ambiente GCP completo

1. **Infraestrutura gerenciada**
   - [ ] Decidir adapter de mensageria final (Pub/Sub ou Redis gerenciado por Memorystore, conforme critério de operação/custo).
   - [ ] Migrar runtime de banco para Cloud SQL com HA e read replica.
   - [ ] Introduzir camada de entrada com Cloud Load Balancing.
   - [ ] Consolidar pipeline com Cloud Build.

2. **Observabilidade e operação**
   - [ ] Métricas centralizadas (backlog, erro, latência, DLQ).
   - [ ] Logs estruturados em plataforma.
   - [ ] Alertas operacionais orientados a SLO.

3. **Segurança de plataforma**
   - [ ] VPC/Private IP para banco.
   - [ ] Gestão de segredos via Secret Manager.
   - [ ] Proteção de borda e rate limiting.
   - [ ] IAM com princípio de menor privilégio.

4. **Escala de dados e analytics**
   - [ ] Ativar particionamento em `competitor_prices` no momento adequado.
   - [ ] Formalizar política de TTL/hit-rate para cache de produtos.
   - [ ] Integrar camada analítica (BigQuery) conforme necessidade de relatórios e histórico.

---
