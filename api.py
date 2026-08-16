from __future__ import annotations

import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile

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


@app.get("/health")
def health() -> dict[str, str]:
    """Verifica se a API está disponível."""
    return {"status": "ok"}


@app.post("/processar")
async def processar_contrato(
    cpf: str = Form(...),
    contrato: UploadFile = File(...),
    x_correlation_id: str | None = Header(None),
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
        result = invoke_pipeline({
            "input_path": str(temporary_pdf),
            "schema_path": str(SCHEMA_PATH),
            "output_dir": str(OUTPUT_DIR),
            "expected_cpf": cpf,
            "correlation_id": x_correlation_id or "",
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
