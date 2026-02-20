# SmartPrice Engine

Motor de precificação competitiva para a PharmaFlow. Ingestão automática de preços de concorrentes via API e geração de sugestões de preço baseadas em regras de negócio (média de mercado - 10% com safety guard de custo + 5%).

## Stack

- **Backend:** Python + FastAPI + PostgreSQL + Redis Streams
- **Frontend:** React + TanStack Start + TanStack Query + Tailwind CSS
- **Infra:** Docker Compose

## Como Rodar

### 1. Iniciar Infraestrutura

```bash
docker compose up --build
```

Aguardar todos os serviços iniciarem (API na porta 8000, Frontend na 3000).

### 2. Popular Banco (Seed + Sugestões)

```bash
cd backend
source .venv-scripts/bin/activate

# Opção A: Script completo (recomendado) - Seed + Geração de sugestões em um comando
LOAD_TEST_ENVIRONMENT=true bash scripts/seed-with-suggestions.sh 1000

# Opção B: Passos separados
LOAD_TEST_ENVIRONMENT=true python scripts/generate_seed_data.py --products 1000
LOAD_TEST_ENVIRONMENT=true python scripts/generate_suggestions_from_prices.py
```

Gera 1.000 produtos, 10.000 preços de concorrentes e calcula as sugestões de preço baseadas na média de mercado (24h).

> **⚠️ Importante:** O seed apenas insere produtos e preços de concorrentes. As sugestões de preço são calculadas em um passo separado a partir dos preços de mercado. Execute o passo 2 acima ou as sugestões não aparecerão no dashboard.

### 3. Acessar Aplicação

- **Frontend:** http://localhost:3000
- **API Docs:** http://localhost:8000/docs

## Fluxo Principal

1. **Ingestão:** Envie preços de concorrentes para `POST /prices/ingest`
2. **Processamento:** Worker calcula média de mercado (24h) e gera sugestão
3. **Aprovação:** No dashboard, revise sugestões pendentes e aprove/rejeite

### Exemplo via curl

```bash
# Ingestão de preços
curl -H 'X-API-Key: test-key-001' \
  -H 'Content-Type: application/json' \
  -d '{"prices":[{"sku":"MED-001","competitor":"Drogasil","price":15.50}]}' \
  http://localhost:8000/prices/ingest

# Listar sugestões pendentes
curl -H 'X-API-Key: test-key-001' \
  'http://localhost:8000/suggestions?status=pending'

# Aprovar sugestão
curl -X POST -H 'X-API-Key: test-key-001' \
  http://localhost:8000/suggestions/{id}/approve
```

## Testes

### Testes de Unidade

```bash
cd backend
pytest
```

### Testes de Carga (Load Tests)

```bash
cd backend
source .venv-scripts/bin/activate

# Rodar todos os testes de carga
LOAD_TEST_ENVIRONMENT=true python scripts/run_all_load_tests.py

# Ou rodar individualmente:

# 1. Seed (já executado acima)
LOAD_TEST_ENVIRONMENT=true python scripts/generate_seed_data.py --products 10000

# 2. API Load Test (578 RPS por 5 min)
LOAD_TEST_ENVIRONMENT=true python scripts/load_test_api.py \
  --scenario sustained --rps 578 --duration 300

# 3. Worker Load Test (100k mensagens)
LOAD_TEST_ENVIRONMENT=true python scripts/load_test_worker.py \
  --messages 100000 --validate-integrity

# 4. Relatório
python scripts/benchmark_report.py \
  --api-metrics results/api_sustained.json \
  --worker-metrics results/worker.json \
  --output results/benchmark.html
```

**Resultados esperados:**
- Worker: 600+ msg/s (atingimos 6,659 msg/s)
- API: Sustenta 578 RPS

## Regras de Negócio

| Regra | Implementação |
|-------|---------------|
| Sugestão | `Média Mercado - 10%` |
| Safety Guard | `max(Sugestão, Custo + 5%)` |
| Janela Temporal | Preços dos últimos 24h |

## Arquitetura GCP

Veja `docs/gcp-architecture.md` para arquitetura de ingestão de 50M preços/dia.

## Parar

```bash
docker compose down
```
