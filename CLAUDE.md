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

### Installation & Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configure `.env`:
- `ANTHROPIC_API_KEY`: Required for extraction agent (Claude API key)
- `ANTHROPIC_MODEL`: Defaults to `claude-opus-5-20250805`; can be overridden with any Claude model
- `INPUT_PDF`: Default input path (optional, can use CLI arg)
- `SCHEMA_PATH`: Defaults to `schemas/output_schema.json`

### Running the Pipeline
```bash
# Basic usage
python main.py --input docIn/entrada.pdf

# With custom schema
python main.py --input docIn/entrada.pdf --schema schemas/custom_schema.json

# With custom output directory
python main.py --input docIn/entrada.pdf --output-dir my_output/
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

## Dependencies & Versions

See `requirements.txt`:
- `langgraph>=0.2.34` — Workflow orchestration
- `anthropic>=0.28.0` — Anthropic Claude API client
- `pydantic>=2.8.0` — Schema validation (used via `TypedDict`)
- `PyMuPDF>=1.24.0` — PDF reading & image extraction
- `python-dotenv>=1.0.1` — Env var loading
- `pytest>=8.0.0` — Testing framework

Note: `reportlab` is used in `scripts/generate_example_contract.py` but not required for pipeline runtime.

## File Structure

```
.
├── main.py                    # Entry point; CLI argument parsing
├── requirements.txt           # Python dependencies
├── .env.example              # Env var template
├── CLAUDE.md                 # This file
├── README.md                 # User-facing overview
├── src/
│   ├── __init__.py
│   ├── models.py             # PipelineState TypedDict definition
│   ├── graph.py              # LangGraph workflow builder
│   └── agents.py             # 4 agents (ingestao, extracao, validacao, publicacao)
├── tests/
│   └── test_pipeline.py      # Unit tests for 3 agents (ingestao, validacao, publicacao)
├── schemas/
│   └── output_schema.json    # Example output schema for loan contracts
├── scripts/
│   └── generate_example_contract.py  # Generates realistic PDF for testing
├── docIn/                    # Input PDF directory
├── docOut/                   # Output CSV & report directory
└── output/                   # Generated PDFs (from scripts)
```

## Testing Notes

- `test_ingestao_ler_pdf_e_schema`: Creates minimal PDF, verifies pages extracted and schema loaded
- `test_validacao_cria_flag_de_revisao`: Validates error detection and `requires_human_review` flag
- `test_publicacao_gera_csv_e_relatorio`: Verifies CSV headers, file creation, and report JSON

**Note**: Extraction agent tests require ANTHROPIC_API_KEY (calls real Claude API), so they must be skipped or mocked in CI. Current test suite only covers ingestion, validation, and publication (safe local tests).

## Troubleshooting

### FileNotFoundError on PDF
- Verify file path is correct
- Check file exists and is readable
- Ensure `.pdf` extension (case-insensitive check)

### PDF is Empty or Has No Pages
- Validate PDF is not corrupted: try opening in PDF viewer first
- `fitz.open()` requires a valid, non-empty PDF

### Invalid JSON from Extraction
- Model may have failed to follow instruction; system prompt enforces JSON output
- Check schema is valid JSON
- Increase `max_tokens` (currently 4096) if response is truncated
- Verify `ANTHROPIC_API_KEY` is set and valid
- Consider reducing schema complexity if model struggles
- Check Claude model ID is valid (e.g., `claude-opus-5-20250805`)

### Type Coercion Failures
- Number fields: ensure strings are comma or period formatted (e.g., "10,50" or "10.50")
- Integer fields: check no decimal points before parsing
- Boolean fields: must be JSON `true`/`false`, not strings

### Output Directory Not Created
- `publicacao()` calls `mkdir(parents=True, exist_ok=True)`, so this is auto-handled
- If fails, check write permissions for parent directory

---

## Recent Migration Notes

**August 2026**: Migrated extraction agent from OpenAI SDK to Anthropic Claude SDK:
- Replaced `openai` (gpt-4o-mini) with `anthropic` SDK (claude-opus-5-20250805)
- Updated image format from OpenAI's `image_url` to Claude's `image` with base64 source
- Changed API calls from `chat.completions.create()` to `messages.create()`
- Updated environment variables: `OPENAI_API_KEY` → `ANTHROPIC_API_KEY`, `OPENAI_MODEL` → `ANTHROPIC_MODEL`
- All 4 agents continue to work as designed; only extraction uses the model API
- See git history for complete diff of changes

**Last Updated**: 2026-08-16  
**Language**: Portuguese (PT-BR) code comments & error messages; English architecture docs
