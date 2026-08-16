# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Pipeline ETL PDF → CSV com LangGraph**: A multi-agent orchestrated ETL pipeline that extracts structured data from PDF documents, validates against a schema, and produces CSV output with validation reports.

The pipeline consists of 4 sequential agents:
1. **Ingestão** (Ingestion): Reads PDF files, converts pages to base64-encoded JPEG images for multimodal processing
2. **Extração** (Extraction): Uses OpenAI's multimodal API (gpt-4o-mini default) to extract records as JSON
3. **Validação** (Validation): Validates extracted records against output schema, performs type coercion, flags issues
4. **Publicação** (Publication): Writes CSV file and JSON validation report; appends `_REVIEW_REQUIRED` suffix when errors exist

## Quick Start

### Installation & Setup (Local)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your ANTHROPIC_API_KEY
```

### Quick Start (Docker + Full Stack)
```bash
docker compose up --build
# API:    http://localhost:8000/docs
# Jaeger: http://localhost:16686
```

Configure `.env`:
- `ANTHROPIC_API_KEY`: Required for extraction agent (Claude API key, format: `sk-ant-...`)
- `ANTHROPIC_MODEL`: Defaults to `claude-opus-5`; can be overridden with any Claude model (e.g., `claude-sonnet-5`, `claude-haiku-4-5-20251001`)
- `INPUT_PDF`: Default input path (optional, can use CLI arg)
- `SCHEMA_PATH`: Defaults to `schemas/output_schema.json`
- `OTEL_ENABLED`: Set to `true` to enable OpenTelemetry tracing (default: `false`)
- `OTEL_EXPORTER_OTLP_ENDPOINT`: Endpoint for OTLP collector (default: `http://localhost:4317`)

### Running the Pipeline

#### CLI Mode
```bash
# Basic usage
python main.py --input docIn/entrada.pdf

# With custom schema
python main.py --input docIn/entrada.pdf --schema schemas/custom_schema.json

# With custom output directory
python main.py --input docIn/entrada.pdf --output-dir my_output/

# With observability enabled
export OTEL_ENABLED=true
python main.py --input docIn/entrada.pdf
```

#### API Mode
```bash
# Local (without Docker)
uvicorn api:app --host localhost --port 8000

# Or via Docker Compose (includes Jaeger + OTEL Collector)
docker compose up -d

# Test the API
curl -X POST http://localhost:8000/processar \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/entrada.pdf" | jq .
```

### Tests
```bash
# Run all tests
pytest

# Run tests with verbose output
pytest -v

# Run a specific test
pytest tests/test_pipeline.py::test_ingestao_ler_pdf_e_schema
```

### Generate Example PDF
```bash
python scripts/generate_example_contract.py
```
This generates a realistic loan contract PDF in `output/pdf/` and copies it to `docIn/`.

## Architecture & Data Flow

### Multi-Service Architecture
The pipeline consists of two cooperating services:

1. **Main API** (`api.py`): Orchestrates PDF processing pipeline via LangGraph
   - Handles multipart form submissions (PDF + CPF)
   - Generates `trace_id` and `correlation_id` for request tracking
   - Propagates trace headers to validation service
   - Returns CSV path, validation report, and trace metadata

2. **Validation Service** (`validation_service.py`): Demonstrates service graph tracing
   - Validates extracted records against business rules (CPF length, contract value limits)
   - Validates CPF format and uniqueness constraints
   - Receives and forwards trace/correlation headers
   - Appears as separate service in Jaeger "System Architecture" view
   - Run on port 8001 (default) for local integration testing

### Pipeline State (TypedDict)
Defined in `src/models.py::PipelineState`. State flows through all 4 agents:
- **Input fields** (set by main/CLI): `input_path`, `schema_path`, `output_dir`
- **Processing fields** (added by agents): `pages`, `schema`, `records`, `validation_errors`, `extraction_errors`
- **Output fields** (set by publication): `output_csv`, `validation_report`, `requires_human_review`

### LangGraph Workflow
Defined in `src/graph.py::build_graph()`. Linear DAG: START → ingestao → extracao → validacao → publicacao → END. Compiled graph is exposed as `pipeline` (callable).

### Schema Format
JSON file with required structure (see `schemas/output_schema.json`):
```json
{
  "columns": [
    {"name": "campo", "type": "string|number|integer|boolean", "required": true|false}
  ]
}
```

Validation rules:
- `type`: enforced via coercion in `_coerce()` (numbers allow comma→dot conversion)
- `required`: non-null/non-empty check (strings, numbers pass through; booleans must be actual bool type)
- Unknown fields in records trigger errors; missing optional fields set to null

## Key Implementation Details

### PDF Processing (Ingestion)
- Uses PyMuPDF (`fitz`) to read PDF pages
- Converts each page to JPEG at 1.5x zoom via `pixmap.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))`
- Encodes as base64 string for OpenAI multimodal API
- Extracts and validates schema before processing pages

### Multimodal Extraction
- Uses Anthropic Claude API (Messages endpoint) for multimodal processing
- Sends system prompt + schema description + all page images in single request
- Images encoded as base64 JPEG with `image` type and `base64` source
- Expects `{"records": [{...}, ...]}` JSON structure in response
- System prompt enforces JSON-only output; `max_tokens=4096` ensures sufficient response capacity

### Validation & Type Coercion
- `_coerce()` function handles type conversion with fallback to null/original value
- Numbers: parses strings, converts comma → dot (handles Brazilian format `10,50`)
- Integers: strict int() conversion
- Strings: always succeed (pass through as-is or convert to str)
- Booleans: must already be bool type (no string coercion)
- Records normalized before CSV export

### Timestamping & Output Naming
- UTC timestamp format: `YYYYMMDDTHHMMSSz` (e.g., `20260816T094302Z`)
- CSV filename: `{input_stem}_{timestamp}{suffix}.csv`
- Suffix: `_REVIEW_REQUIRED` if validation errors exist, else empty
- Report always generated alongside CSV with same name + `_validation_report.json`

## Common Development Tasks

### Adding a New Schema Field
1. Update `schemas/output_schema.json` with new `{"name": "field", "type": "...", "required": bool}`
2. Update extraction prompt in `src/agents.py::extracao()` if needed (schema is auto-passed)
3. Update test PDF/records if testing that field

### Debugging Extraction Issues
1. Check Anthropic API key and model availability (use valid Claude model ID)
2. Review `validation_errors` in output JSON report
3. The extraction agent sends schema + all pages in one request; inspect actual model response:
   ```python
   response = client.messages.create(...)
   print(response.content[0].text)  # Raw response text before parsing
   ```
4. If model response is malformed, increase `max_tokens` or simplify schema
5. Verify images are properly base64-encoded JPEG (1.5x zoom applied in ingestion)

### Modifying Validation Rules
- Type coercion: edit `_coerce()` in `src/agents.py`
- Required field checks: edit condition in `validacao()` agent
- New validation rules: add error appends in `validacao()` loop

### Testing Custom PDFs
1. Place PDF in `docIn/`
2. Ensure `schemas/output_schema.json` matches expected fields
3. Run pipeline: `python main.py --input docIn/your_file.pdf`
4. Check output in `docOut/` and validation report for errors

## Multi-Service Development

### Understanding the Validation Service

`validation_service.py` is a standalone FastAPI application that demonstrates how to integrate a secondary microservice into the observability stack. It provides two endpoints:

- **POST `/validar-registros`**: Validates extracted records (CPF, contract value, contract number) against business rules
- **POST `/validar-cpf`**: Performs detailed CPF validation (format, digit count, repeated digits)

Both endpoints accept and forward `x-trace-id` and `x-correlation-id` headers, enabling distributed tracing across services.

### Running Validation Service Locally

**Terminal 1** - Start validation service:
```bash
python validation_service.py
# Listens on http://localhost:8001
```

**Terminal 2** - Start main API:
```bash
export OTEL_ENABLED=true
uvicorn api:app --reload --port 8000
```

**Terminal 3** - Start OTEL Collector and Jaeger (optional, for visualization):
```bash
docker run -d \
  --name otel-collector \
  -p 4317:4317 \
  -p 16686:16686 \
  otel/opentelemetry-collector-contrib:latest
```

### Testing Multi-Service Tracing

**Send a request with correlation_id**:
```bash
CORR_ID="550e8400-e29b-41d4-a716-446655440000"
curl -X POST http://localhost:8000/processar \
  -H "correlationId: $CORR_ID" \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/entrada.pdf" | jq .
```

**View trace in Jaeger**:
1. Open http://localhost:16686
2. Service dropdown: select `etl-pdf-csv`
3. Find the trace (look for your `correlation_id`)
4. Expand trace to see:
   - Root span: `pipeline.orquestracao` (main API)
   - Child spans: `pipeline.ingestao`, `pipeline.extracao`, `pipeline.validacao`, `pipeline.publicacao`
   - Each span shows `correlation_id` attribute

**Integration Testing Checklist**:
- [ ] Both services start without errors
- [ ] API health check: `curl http://localhost:8000/health`
- [ ] Validation service health check: `curl http://localhost:8001/health`
- [ ] Send request with custom `correlationId` header
- [ ] Verify `correlation_id` in API response matches header
- [ ] Check Jaeger trace has both services in dependency graph
- [ ] Confirm span attributes include `correlation_id` and `trace_id`

### Calling Validation Service from Main API

The main API (in `api.py`) can call the validation service using the trace propagation pattern:

```python
import httpx
from src.observability import get_trace_id, get_correlation_id

async def call_validation_service(cpf: str, valor: float) -> dict:
    """Call validation service with trace headers"""
    headers = {
        "x-trace-id": get_trace_id(),
        "x-correlation-id": get_correlation_id(),
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8001/validar-registros",
            json={"cpf_cliente": cpf, "valor_contrato": valor},
            headers=headers,
        )
    return response.json()
```

### Docker Compose with Validation Service

To run both services in Docker (optional enhancement):

```yaml
# docker-compose.override.yml (extend docker-compose.yml)
services:
  validation-service:
    build:
      context: .
      dockerfile: Dockerfile.validation
    ports:
      - "8001:8001"
    environment:
      OTEL_ENABLED: "true"
      OTEL_SERVICE_NAME: validation-service
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
    depends_on:
      - otel-collector
```

Then run:
```bash
docker compose -f docker-compose.yml -f docker-compose.override.yml up
```

## Dependencies & Versions

See `requirements.txt`:
- `langgraph>=0.2.34` — Workflow orchestration
- `anthropic>=0.28.0` — Anthropic Claude API client
- `pydantic>=2.8.0` — Schema validation (used via `TypedDict`)
- `PyMuPDF>=1.24.0` — PDF reading & image extraction
- `python-dotenv>=1.0.1` — Env var loading
- `pytest>=8.0.0` — Testing framework

Note: `reportlab` is used in `scripts/generate_example_contract.py` but not required for pipeline runtime.

## API Endpoints (FastAPI)

**Health Check**:
```bash
GET /health
# Response: {"status": "ok"}
```

**Process Contract** (multipart/form-data):
```bash
POST /processar
- Form fields:
  - cpf: string (e.g., "384.729.150-06")
  - contrato: file (PDF upload)
- Optional headers:
  - correlationId: UUID for request tracking (auto-generated if omitted)

# Response:
{
  "status": "sucesso|revisao_humana",
  "requires_human_review": boolean,
  "csv": "/path/to/result.csv",
  "relatorio_validacao": "/path/to/report.json",
  "erros": [],
  "trace_id": "abc123...",
  "correlation_id": "123e4567-e89b-12d3-a456-426614174000",
  "inicio": "2026-08-16T13:21:33...",
  "fim": "2026-08-16T13:21:37...",
  "duracao_ms": 4020.32
}
```

### Trace Propagation & Correlation ID

The API automatically generates a **trace_id** (distributed tracing ID) and **correlation_id** (business correlation identifier) for each request:

- **trace_id**: OpenTelemetry span ID, links all spans across main API → validation service → Jaeger
- **correlation_id**: Business transaction ID, passed via `correlationId` header; auto-generated if omitted

**Example with custom correlation_id**:
```bash
curl -X POST http://localhost:8000/processar \
  -H "correlationId: 123e4567-e89b-12d3-a456-426614174000" \
  -F "cpf=384.729.150-06" \
  -F "contrato=@docIn/entrada.pdf"
```

Both IDs appear in the API response and span attributes in Jaeger, enabling end-to-end request tracing.

**Swagger Docs**: `http://localhost:8000/docs`

## Observability & Tracing (OpenTelemetry + Jaeger)

### Stack Overview
- **API Container** sends traces to **OTEL Collector** (gRPC port 4317)
- **OTEL Collector** forwards to **Jaeger** (OTLP exporter)
- **Jaeger UI** at `http://localhost:16686` visualizes traces

### Trace Structure
Each pipeline execution creates:
- Root span: `pipeline.orquestracao` (total duration)
- Child spans: `pipeline.ingestao`, `pipeline.extracao`, `pipeline.validacao`, `pipeline.publicacao`
- Each span includes: `trace_id`, `inicio`, `fim`, `duracao_ms`, `agente`

### Enabling Observability
```bash
# Local (CLI)
export OTEL_ENABLED=true
python main.py --input docIn/entrada.pdf

# Docker (automatic via docker-compose.yml)
docker compose up -d
# Jaeger at http://localhost:16686
```

### Viewing Traces

**Single Service (main API only)**:
1. Access Jaeger: http://localhost:16686
2. Select service: `etl-pdf-csv`
3. Click "Find Traces"
4. Or paste `trace_id` from API response into search

**Multi-Service Traces (main API + validation service)**:
1. Send request to API with validation service running (see Multi-Service Development section below)
2. In Jaeger, select either `etl-pdf-csv` or `validation-service` from dropdown
3. View "Service Graph" tab to see dependencies between services
4. Trace details show how `correlation_id` is propagated through both services
5. Each service appears as separate node in architecture graph

**Trace Header Propagation**:
- Main API generates `trace_id` and `correlation_id`
- Passes both headers to validation service via HTTP calls
- Jaeger correlates spans across services using `trace_id`
- Business logic can use `correlation_id` for request matching

## File Structure

```
.
├── main.py                         # Entry point; CLI argument parsing
├── api.py                          # FastAPI server; orchestrates PDF pipeline
├── validation_service.py           # Separate validation microservice; demonstrates service graph tracing
├── requirements.txt                # Python dependencies
├── .env.example                    # Env var template
├── Dockerfile                      # Container image (for main API)
├── docker-compose.yml              # API + OTEL Collector + Jaeger (main services)
├── otel-collector-config.yaml      # OTEL Collector config
├── CLAUDE.md                       # This file
├── README.md                       # User-facing overview
├── src/
│   ├── __init__.py
│   ├── models.py                   # PipelineState TypedDict definition
│   ├── graph.py                    # LangGraph workflow builder
│   ├── agents.py                   # 4 agents (ingestao, extracao, validacao, publicacao)
│   └── observability.py            # OpenTelemetry integration; trace propagation setup
├── tests/
│   ├── test_pipeline.py            # Unit tests for 3 agents
│   └── curl/                       # HTTP request examples
│       ├── health.http
│       ├── processar.http
│       └── revisao-humana.http
├── schemas/
│   └── output_schema.json          # Example output schema for loan contracts
├── scripts/
│   ├── generate_example_contract.py # Generates realistic PDF for testing
│   └── generate_entrada_variants.py # Generates PDF variants for batch testing
├── docIn/                          # Input PDF directory
├── docOut/                         # Output CSV & report directory
└── output/                         # Generated PDFs (from scripts)
```

## Testing Notes

- `test_ingestao_ler_pdf_e_schema`: Creates minimal PDF, verifies pages extracted and schema loaded
- `test_validacao_cria_flag_de_revisao`: Validates error detection and `requires_human_review` flag
- `test_publicacao_gera_csv_e_relatorio`: Verifies CSV headers, file creation, and report JSON

**Note**: Extraction agent tests require ANTHROPIC_API_KEY (calls real Claude API), so they must be skipped or mocked in CI. Current test suite only covers ingestion, validation, and publication (safe local tests).

## Troubleshooting

### API / Docker Issues

**Port Already in Use (8000, 16686, 4317)**
```bash
# Find and kill process
lsof -i :8000 | grep LISTEN | awk '{print $2}' | xargs kill -9

# Or use different port
docker compose -f docker-compose.yml -p my_project up -d
```

**"Connection refused" to localhost:8000**
- Ensure API started: `docker compose ps` (check api container is running)
- Wait 10-15 seconds for container to initialize
- Check logs: `docker compose logs api`

**"invalid x-api-key"**
- Verify `ANTHROPIC_API_KEY` in `.env` (not placeholder)
- Ensure key format is correct: `sk-ant-...`
- Rebuild API image if changed `.env`: `docker compose build --no-cache api`

**Jaeger empty / no traces appearing**
- Check `OTEL_ENABLED=true` (automatic in docker-compose.yml)
- Verify OTEL Collector running: `docker compose ps otel-collector`
- Check collector logs: `docker compose logs otel-collector`
- Wait 5-10 seconds for batch processor to flush
- Make a fresh request to generate new traces

**Docker build fails**
```bash
# Clean rebuild
docker compose down
docker system prune -a
docker compose build --no-cache
docker compose up
```

### CLI/Local Issues

**FileNotFoundError on PDF**
- Verify file path is correct (relative to project root)
- Check file exists and is readable: `ls -la docIn/entrada.pdf`
- Ensure `.pdf` extension (case-insensitive)

**PDF is Empty or Has No Pages**
- Validate PDF is not corrupted: try opening in PDF viewer
- `fitz.open()` requires valid, non-empty PDF
- Run: `python -c "import fitz; fitz.open('docIn/entrada.pdf'); print('OK')"`

**"Model not found: claude-opus-5-20250805"**
- Use valid Claude model: `claude-opus-5`, `claude-sonnet-5`, `claude-haiku-4-5-20251001`
- Update `.env`: `ANTHROPIC_MODEL=claude-opus-5`

**Invalid JSON from Extraction**
- Model may fail to follow JSON instruction
- Verify schema is valid JSON: `python -m json.tool schemas/output_schema.json`
- Check `ANTHROPIC_API_KEY` is valid and model ID exists
- Increase `max_tokens` (currently 4096) if response is truncated
- Simplify schema if model struggles

### Type Coercion Failures
- **Number fields**: Use comma or period format (e.g., "10,50" or "10.50")
- **Integer fields**: No decimal points (e.g., "42", not "42.0")
- **Boolean fields**: Must be JSON `true`/`false`, not strings
- **String fields**: Always succeed (pass through as-is)

### Output Directory Not Created
- `publicacao()` auto-creates via `mkdir(parents=True, exist_ok=True)`
- If fails, check write permissions: `touch docOut/test && rm docOut/test`

### Multi-Service & Trace Propagation Issues

**Validation Service won't start**
```bash
# Check if port 8001 is in use
lsof -i :8001

# Kill existing process and restart
python validation_service.py
```

**correlation_id not appearing in traces**
- Ensure `OTEL_ENABLED=true` on both services
- Verify `x-correlation-id` header is passed in requests: `curl -H "x-correlation-id: <uuid>" ...`
- Check OTEL Collector logs: `docker compose logs otel-collector`

**Service Graph not showing in Jaeger**
- Both services must send traces to same OTEL Collector (check `OTEL_EXPORTER_OTLP_ENDPOINT`)
- Both must have `OTEL_ENABLED=true`
- Wait 5-10 seconds after requests; Jaeger batch processor needs time to flush
- Refresh browser (Jaeger UI caches service list)

**trace_id mismatch between services**
- If main API trace differs from validation service trace in Jaeger:
  - Ensure headers are correctly propagated: check `src/observability.py` for `get_trace_id()` implementation
  - Verify validation service receives `x-trace-id` header
  - Check logs: `print(response.headers)` to confirm header passed

**"Connection refused" calling validation service from API**
- Ensure validation service is running on port 8001: `curl http://localhost:8001/health`
- Check firewall/network: both services must be on same network
- In Docker, use service name instead of localhost: `http://validation-service:8001`

---

## Recent Migration Notes

**August 2026**: Migrated extraction agent from OpenAI SDK to Anthropic Claude SDK:
- Replaced `openai` (gpt-4o-mini) with `anthropic` SDK (claude-opus-5-20250805)
- Updated image format from OpenAI's `image_url` to Claude's `image` with base64 source
- Changed API calls from `chat.completions.create()` to `messages.create()`
- Updated environment variables: `OPENAI_API_KEY` → `ANTHROPIC_API_KEY`, `OPENAI_MODEL` → `ANTHROPIC_MODEL`
- All 4 agents continue to work as designed; only extraction uses the model API
- See git history for complete diff of changes

## Recent Updates (Aug 2026)

**API & Observability Stack**:
- Added FastAPI REST endpoint at `/processar` for contract processing
- Integrated OpenTelemetry tracing with Jaeger visualization
- Docker Compose setup with API, OTEL Collector, and Jaeger
- Full observability: traces, spans, logs for all 4 agents
- HTTP request examples in `tests/curl/` for VS Code REST Client

**CLI & API Parity**:
- Both CLI and API use same `invoke_pipeline()` function
- Both support observability (via `OTEL_ENABLED` env var)
- API adds multipart file upload and HTTP response envelope
- Both generate identical CSV, reports, and trace data

**Trace Propagation & Multi-Service Architecture** (Recent):
- Added `correlation_id` support for business request tracking
- Implemented manual trace propagation via HTTP headers (`x-trace-id`, `x-correlation-id`)
- Added standalone `validation_service.py` microservice for demonstrating service graph tracing
- Validation service validates extracted records and CPF against business rules
- Both services share OpenTelemetry integration; traces correlate via `trace_id`
- Jaeger "Service Graph" view shows dependencies between main API and validation service
- `correlation_id` parameter auto-generated or passed via `correlationId` header for business tracking

---

**Last Updated**: 2026-08-16  
**Language**: Portuguese (PT-BR) code comments & error messages; English architecture docs  
**Status**: Production-ready with full observability stack
