# Colecionador ECV · Garimpo de camisas do Vitória

Site que reúne todas as camisas do Esporte Clube Vitória à venda nas lojas de colecionismo.
Um robô passa nas lojas todo dia às 6h da manhã e atualiza a lista sozinho. Custo: zero.

## Como está organizado

| Pasta / arquivo | O que é |
|---|---|
| `docs/index.html` | O site |
| `docs/dados.json` | A lista de camisas (o robô atualiza todo dia) |
| `robo/fontes.json` | **A lista de lojas.** É o único arquivo que você precisa editar |
| `robo/coletar.py` | O robô |
| `.github/workflows/atualizar.yml` | O despertador do robô (todo dia às 6h17) |

## Incluir uma loja nova

1. Abra `robo/fontes.json` no GitHub e clique no lápis (Edit).
2. Copie um bloco de uma loja parecida e troque o nome e o endereço.
3. Clique em **Commit changes**. No dia seguinte a loja já aparece no radar.

Tipos de loja: `shopify`, `woocommerce`, `nuvemshop` (precisa das `paginas` de busca), `wix`, `pagina`, `olx`, `mercadolivre`.
Se não souber o tipo, peça ao Claude para descobrir.

## Rodar o robô na hora

Aba **Actions** → **Atualizar camisas** → **Run workflow**.

## Mercado Livre (opcional, grátis)

1. Crie a aplicação em developers.mercadolivre.com.br.
2. No GitHub: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
3. Crie `ML_CLIENT_ID` (o App ID) e `ML_CLIENT_SECRET` (a Secret Key).

Sem essas chaves o robô só pula o Mercado Livre, sem dar problema no resto.
