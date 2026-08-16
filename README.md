# Pipeline ETL de contratos PDF para CSV

Pipeline didático em Python que lê um contrato PDF, extrai dados com um modelo multimodal e gera CSV. A orquestração usa LangGraph e possui quatro agentes:

```text
ingestao -> extracao -> validacao -> publicacao
```

O mesmo pipeline pode ser executado diretamente pelo CLI ou por uma API FastAPI.

## Motivação e História

Este projeto nasceu como uma **prova de conceito para estudar a certificação CCAF da Anthropic**. A ideia era simples: construir algo prático que unisse conhecimento técnico com expertise do domínio. Como trabalho no setor financeiro há anos processando contratos e empréstimos, decidi trazer essa experiência para o projeto em vez de usar exemplos genéricos — **aproveitar a própria expertise sempre torna o aprendizado mais interessante**.

A arquitetura de **4 agentes orquestrados** representa o "sweet spot" didático: um único agente seria apenas um script Python (sem orquestração), enquanto mais agentes seria over-engineering. Os 4 agentes (Ingestão → Extração → Validação → Publicação) demonstram um fluxo real de processamento de dados.

O diferencial foi integrar **observabilidade centralizada com Jaeger + OpenTelemetry** — não apenas logs no console, mas traçabilidade distribuída como em ambientes produtivos reais. Isso força reflexão sobre microserviços, monitoramento e performance desde o começo.

**O aprendizado principal**: Com IA como code buddy (Claude, Claude Code, e API), foi possível materializar uma ideia complexa em poucas horas — algo que levaria semanas sem essas ferramentas. A mensagem que fica é: **reserve tempo para criar coisas que te dão prazer, prepare-se para certificações fazendo (não só assistindo), e compartilhe o que aprende com a comunidade**.

---

## Estrutura do projeto

```text
.
├── api.py                         # API FastAPI
├── main.py                        # Entrada CLI
├── src/
│   ├── agents.py                  # Quatro agentes ETL
│   ├── graph.py                   # Grafo LangGraph
│   ├── models.py                  # Estado compartilhado
│   └── observability.py           # Traces e logs OpenTelemetry
├── schemas/output_schema.json     # Contrato das colunas do CSV
├── docIn/                         # PDFs de entrada
├── docOut/                        # CSVs e relatórios gerados
├── output/pdf/                    # PDFs de exemplo
├── docker-compose.yml             # API + Collector + Jaeger
└── otel-collector-config.yaml     # Configuração OTLP
```

## Instalação local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configure no `.env`:

```env
ANTHROPIC_API_KEY=sua-chave-api
ANTHROPIC_MODEL=claude-opus-5
SCHEMA_PATH=schemas/output_schema.json
OTEL_ENABLED=false
OTEL_SERVICE_NAME=etl-pdf-csv
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

O `ANTHROPIC_MODEL` pode ser trocado por outro modelo Claude compatível (ex: `claude-sonnet-5`, `claude-opus-5`). A observability pode ser habilitada localmente exportando `OTEL_ENABLED=true`.

## Quick Start (5 minutos)

### 1. Instalação
```bash
git clone <repo>
cd desafio-etl-pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Adicione sua ANTHROPIC_API_KEY no .env
```

### 2. Teste Rápido (CLI)
```bash
python main.py --input docIn/entrada.pdf
```

### 3. Teste com Observability (Docker)
```bash
docker compose up -d
curl -X POST http://localhost:8000/processar \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/entrada.pdf"
open http://localhost:16686  # Visualizar traces
```

---

## Entrada e Schema

O PDF deve ser colocado em `docIn/`. O projeto inclui um exemplo em:

```text
docIn/entrada.pdf
```

O schema atual extrai:

| Campo | Tipo | Obrigatório |
|---|---|---|
| `cpf_cliente` | string | sim |
| `numero_contrato` | string | sim |
| `nome_cliente` | string | sim |
| `data_contrato` | string | sim |
| `data_final` | string | sim |
| `valor_contrato` | number | sim |

Para alterar as colunas, edite [schemas/output_schema.json](schemas/output_schema.json).

## Execução pelo CLI

```bash
python main.py --input docIn/contrato_emprestimo_consignado_exemplo.pdf
```

Parâmetros disponíveis:

```bash
python main.py \
  --input docIn/contrato.pdf \
  --schema schemas/output_schema.json \
  --output-dir docOut
```

Ao final, o CLI informa o CSV, o relatório de validação, o `trace_id` e a duração da execução.

## Execução pela API

Inicie a API localmente:

```bash
uvicorn api:app --reload
```

Documentação interativa:

```text
http://127.0.0.1:8000/docs
```

### Health check

```bash
curl http://127.0.0.1:8000/health
```

Resposta:

```json
{"status": "ok"}
```

### Processamento de contrato

O endpoint `POST /processar` recebe multipart/form-data:

- `cpf`: CPF informado pelo solicitante.
- `contrato`: arquivo PDF do contrato.
- Header `correlationId`: UUID usado para rastrear a requisição.

Exemplo:

```bash
curl -X POST http://127.0.0.1:8000/processar \
  -H "correlationId: 123e4567-e89b-12d3-a456-426614174000" \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/contrato_emprestimo_consignado_exemplo.pdf"
```

Resposta de sucesso:

```json
{
  "status": "sucesso",
  "requires_human_review": false,
  "csv": "docOut/resultado.csv",
  "relatorio_validacao": "docOut/resultado_validation_report.json",
  "erros": [],
  "trace_id": "abc123...",
  "inicio": "2026-08-16T12:00:00+00:00",
  "fim": "2026-08-16T12:00:04+00:00",
  "duracao_ms": 4000.12
}
```

O CPF recebido é comparado com o CPF extraído do PDF. Se houver divergência, campo obrigatório ausente ou outro erro de validação, o resultado recebe `requires_human_review: true` e os arquivos são publicados com o sufixo `_REVIEW_REQUIRED`.

## Saídas

Os resultados ficam em `docOut/`:

- CSV com os registros extraídos.
- `validation_report.json` com erros e indicação de revisão humana.

Nenhum arquivo de saída existente é sobrescrito; os nomes recebem timestamp.

## Observabilidade com OpenTelemetry

Cada execução cria um **trace distribuído** com:

- **Trace raiz**: `pipeline.orquestracao` (tempo total da pipeline)
- **Spans dos agentes**:
  - `pipeline.ingestao` (leitura do PDF)
  - `pipeline.extracao` (chamada ao modelo Claude)
  - `pipeline.validacao` (validação contra schema)
  - `pipeline.publicacao` (escrita do CSV)

Cada span contém:

```json
{
  "trace_id": "abc123...",
  "inicio": "2026-08-16T13:25:43.280627+00:00",
  "fim": "2026-08-16T13:25:47.086197+00:00",
  "duracao_ms": 3805.57,
  "agente": "extracao"
}
```

### Habilitando Observabilidade Localmente

```bash
export OTEL_ENABLED=true
python main.py --input docIn/entrada.pdf
```

Ou via Docker Compose (veja seção abaixo).

## Docker: API, OpenTelemetry Collector e Jaeger

Toda a stack (API + Observability) pode ser executada via Docker Compose:

```bash
docker compose up --build
```

### Serviços Disponíveis

| Serviço | Endereço | Porta | Função |
|---|---|---|---|
| **API** | `http://localhost:8000` | 8000 | Processamento de contratos |
| **Docs Swagger** | `http://localhost:8000/docs` | 8000 | Documentação interativa |
| **Jaeger UI** | `http://localhost:16686` | 16686 | Visualização de traces |
| **OTLP Collector** | `localhost:4317` | 4317 (gRPC) | Recebe traces |
| **OTLP Collector** | `localhost:4318` | 4318 (HTTP) | Recebe traces |

### Fluxo de Telemetria

```text
┌─────────────┐
│  API FastAPI│ (OTEL_ENABLED=true)
└──────┬──────┘
       │ (envia traces via gRPC 4317)
       ▼
┌─────────────────────────┐
│ OTEL Collector          │
│ (otel-collector:4317)   │
└──────┬──────────────────┘
       │
       ├──► Jaeger (localhost:16686)
       └──► Debug logs
```

### Usando a API no Docker

```bash
# 1. Iniciar os serviços
docker compose up -d

# 2. Aguardar inicialização (10-15 segundos)
sleep 15

# 3. Verificar health
curl http://localhost:8000/health

# 4. Processar contrato
curl -X POST http://localhost:8000/processar \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/entrada.pdf"

# 5. Acessar Jaeger UI
open http://localhost:16686
# ou no Linux:
# xdg-open http://localhost:16686
```

### Rastreando Execuções no Jaeger

1. Acesse: **http://localhost:16686**
2. Na dropdown "Service", selecione: **`etl-pdf-csv`**
3. Clique em **"Find Traces"**
4. Selecione um trace para ver:
   - Tempo de cada agente
   - Dependências entre spans
   - Logs detalhados por agente

Você pode filtrar por `trace_id` obtido na resposta da API:

```bash
# Resposta da API contém:
{
  "trace_id": "abc123def456...",
  ...
}

# No Jaeger, copie o trace_id no campo de busca
```

### Monitorando Logs do Collector

```bash
docker compose logs -f otel-collector
```

### Parando os Serviços

```bash
docker compose down

# Com limpeza de volumes (remove dados)
docker compose down -v
```

### Variáveis de Ambiente no Docker

O `docker-compose.yml` define:

```yaml
environment:
  OTEL_ENABLED: "true"           # Observability ativada
  OTEL_SERVICE_NAME: etl-pdf-csv # Nome do serviço no Jaeger
  OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
  ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
  ANTHROPIC_MODEL: ${ANTHROPIC_MODEL:-claude-opus-5}
```

O arquivo `.env` deve estar no diretório do projeto com sua chave API.

## Testes

### Testes Unitários

```bash
# Todos os testes
pytest -v

# Com coverage
pytest --cov=src
```

Os testes cobrem:
- **Ingestão**: leitura do PDF e extração de páginas
- **Validação**: detecção de erros e flag de revisão humana
- **Publicação**: geração do CSV e relatório JSON

**Nota**: Testes de extração requerem `ANTHROPIC_API_KEY` válida, pois chamam a API real.

### Testes HTTP no VS Code

Use a extensão **REST Client** do VS Code. Exemplos em `tests/curl/`:

```text
tests/curl/
├── health.http          # Verifica disponibilidade da API
├── processar.http       # Processa contrato com CPF válido
└── revisao-humana.http  # CPF divergente (gera flag de revisão)
```

**Para executar**:

1. Inicie a API:
   ```bash
   # Localmente
   uvicorn api:app --reload

   # Ou via Docker
   docker compose up -d
   ```

2. Abra qualquer arquivo `.http` no VS Code
3. Clique em **"Send Request"** (acima da requisição)
4. Veja a resposta no painel lateral

### Exemplo: Testar com cURL

```bash
# Health check
curl http://localhost:8000/health

# Processar contrato
curl -X POST http://localhost:8000/processar \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/entrada.pdf" \
  | jq .
```

---

## CLI vs API: Quando Usar

| Aspecto | CLI | API |
|---|---|---|
| **Acionamento** | Manual / Scripts | HTTP / Integração |
| **Arquitetura** | Local / Standalone | Serviço escalável |
| **Observability** | Via env var `OTEL_ENABLED` | Automática (Docker) |
| **Exemplo de uso** | Batch processing | Microserviço / webhook |
| **Deployment** | Git clone + venv | Docker + orquestração |

### Use CLI Quando:

- Executar a pipeline em scripts de batch
- Testar localmente sem Docker
- Integrar com sistemas de arquivos
- Processar PDFs em lote

**Exemplo**:
```bash
for pdf in docIn/*.pdf; do
  python main.py --input "$pdf"
done
```

### Use API Quando:

- Expor a pipeline como serviço HTTP
- Integrar com aplicações web/mobile
- Rastrear execuções em tempo real (Jaeger)
- Escalar horizontalmente
- Monitorar com observability

**Exemplo**:
```bash
docker compose up
# API pronta em http://localhost:8000
# Jaeger em http://localhost:16686
```

---

## Troubleshooting

### "invalid x-api-key"
- Verifique se `ANTHROPIC_API_KEY` está configurada no `.env`
- Confirme que a chave é válida (formato `sk-ant-...`)

### "Model not found: claude-opus-5-20250805"
- Use um modelo válido: `claude-opus-5`, `claude-sonnet-5`, `claude-haiku-4-5-20251001`
- Defina em `.env`: `ANTHROPIC_MODEL=claude-opus-5`

### "PDF não encontrado"
- Coloque o PDF em `docIn/`
- Use caminho relativo: `--input docIn/seu_pdf.pdf`

### Jaeger vazio / sem traces
- Certifique-se que `OTEL_ENABLED=true` (em Docker é automático)
- Execute: `docker compose logs otel-collector` para verificar se está recebendo dados
- Aguarde 5-10 segundos após a requisição para o trace aparecer

### Contêiner API não sobe
```bash
# Verificar logs
docker compose logs api

# Reconstruir
docker compose build --no-cache api
docker compose up
```

---

## Arquitetura

```
┌─────────────────────────────────────────────────┐
│          Pipeline ETL (LangGraph)               │
├─────────────────────────────────────────────────┤
│                                                 │
│  CLI (main.py)          FastAPI (api.py)        │
│        │                       │                │
│        └───┬───────────────────┘                │
│            │                                    │
│            ▼                                    │
│  ┌─────────────────────────────────────┐       │
│  │      Grafo LangGraph (graph.py)     │       │
│  │  START ──► ingestao ──┐             │       │
│  │                       ├─► extracao ─┤       │
│  │                       ├─► validacao ┤       │
│  │                       └─► publicacao│       │
│  │                                ││   │       │
│  │                                └┴──► END   │
│  └─────────────────────────────────────┘       │
│            │                  │                │
│        CSV │              Spans │ OpenTelemetry
│            ▼                  ▼                │
│        docOut/            Jaeger UI            │
└─────────────────────────────────────────────────┘
```

---

## Referências

- **LangGraph**: https://github.com/langchain-ai/langgraph
- **Anthropic API**: https://docs.anthropic.com
- **OpenTelemetry**: https://opentelemetry.io
- **Jaeger**: https://www.jaegertracing.io
