from __future__ import annotations

import os
import uuid
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from opentelemetry import trace

from src.graph import invoke_pipeline

load_dotenv()

app = FastAPI(
    title="Pipeline de Contratos",
    description="Extrai dados de contratos PDF e exporta CSV usando LangGraph.",
    version="1.0.0",
)

BASE_DIR = Path(__file__).parent
INPUT_DIR = BASE_DIR / "docIn"
OUTPUT_DIR = BASE_DIR / "docOut"
SCHEMA_PATH = BASE_DIR / os.getenv("SCHEMA_PATH", "schemas/output_schema.json")
VALIDATION_SERVICE_URL = os.getenv("VALIDATION_SERVICE_URL", "http://localhost:8001")


@app.get("/health")
def health() -> dict[str, str]:
    """Verifica se a API está disponível."""
    return {"status": "ok"}


@app.post("/processar")
async def processar_contrato(
    cpf: str = Form(...),
    contrato: UploadFile = File(...),
    correlation_id: str | None = Header(None, alias="correlationId"),
) -> dict:
    """Recebe CPF, contrato PDF e correlation ID, executa a esteira e retorna os arquivos gerados."""
    if not cpf.strip():
        raise HTTPException(status_code=400, detail="O campo cpf é obrigatório.")
    if contrato.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="O arquivo contrato deve ser um PDF.")

    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    temporary_pdf = INPUT_DIR / f"api_{uuid.uuid4().hex}.pdf"
    try:
        temporary_pdf.write_bytes(await contrato.read())

        # Validar CPF usando serviço de validação (com propagação de trace)
        try:
            # Extrair trace_id da span atual para propagação manual
            current_span = trace.get_current_span()
            span_context = current_span.get_span_context()
            trace_id = format(span_context.trace_id, '032x')
            span_id = format(span_context.span_id, '016x')

            async with httpx.AsyncClient() as client:
                validation_response = await client.post(
                    f"{VALIDATION_SERVICE_URL}/validar-cpf",
                    params={"cpf": cpf},
                    headers={
                        # W3C Trace Context para propagação entre serviços
                        "traceparent": f"00-{trace_id}-{span_id}-01",
                        # Seu correlation ID customizado
                        "correlationId": correlation_id or "",
                    },
                    timeout=5.0,
                )
                if validation_response.status_code != 200:
                    raise HTTPException(status_code=422, detail="Validação de CPF falhou")
        except httpx.RequestError:
            # Validação service não disponível - continuar mesmo assim
            pass

        result = invoke_pipeline({
            "input_path": str(temporary_pdf),
            "schema_path": str(SCHEMA_PATH),
            "output_dir": str(OUTPUT_DIR),
            "expected_cpf": cpf,
            "correlation_id": correlation_id or "",
        })
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except (RuntimeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    finally:
        temporary_pdf.unlink(missing_ok=True)

    return {
        "status": "revisao_humana" if result["requires_human_review"] else "sucesso",
        "requires_human_review": result["requires_human_review"],
        "csv": result["output_csv"],
        "relatorio_validacao": result["validation_report"],
        "erros": result.get("validation_errors", []),
        "trace_id": result["trace_id"],
        "correlation_id": result.get("correlation_id", ""),
        "inicio": result["started_at"],
        "fim": result["finished_at"],
        "duracao_ms": result["duration_ms"],
    }
