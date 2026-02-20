#!/bin/bash
# Seed Data + Suggestions Generator
# Popula o banco com produtos, preços de concorrentes e gera sugestões de preço

set -e

echo "🚀 SmartPrice Seed + Suggestions Generator"
echo "=========================================="

# Check environment
if [ -z "$LOAD_TEST_ENVIRONMENT" ]; then
    echo "❌ ERRO: Variável LOAD_TEST_ENVIRONMENT não definida"
    echo "   Execute: export LOAD_TEST_ENVIRONMENT=true"
    exit 1
fi

# Default values
PRODUCTS=${1:-1000}
PRICES_PER_PRODUCT=${2:-10}

echo ""
echo "📦 Configuração:"
echo "   Produtos: $PRODUCTS"
echo "   Preços por produto: $PRICES_PER_PRODUCT"
echo ""

# Step 1: Generate seed data
echo "⏳ Passo 1/2: Gerando produtos e preços de concorrentes..."
python scripts/generate_seed_data.py \
    --products "$PRODUCTS" \
    --prices-per-product "$PRICES_PER_PRODUCT"

echo ""
echo "⏳ Passo 2/2: Calculando médias de mercado e gerando sugestões..."
python scripts/generate_suggestions_from_prices.py

echo ""
echo "✅ Concluído! Os dados devem aparecer no frontend em instantes."
echo ""
echo "🌐 Acesse: http://localhost:3000"
