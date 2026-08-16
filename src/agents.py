from __future__ import annotations

import base64
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz
from anthropic import Anthropic

from .models import PipelineState


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _load_schema(path: str) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as file:
        schema = json.load(file)
    columns = schema.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ValueError("O schema deve conter uma lista não vazia em 'columns'.")
    for column in columns:
        if not isinstance(column, dict) or not column.get("name") or not column.get("type"):
            raise ValueError("Cada coluna deve possuir 'name' e 'type'.")
    return schema


def ingestao(state: PipelineState) -> PipelineState:
    input_path = Path(state["input_path"])
    if not input_path.exists():
        raise FileNotFoundError(f"PDF não encontrado: {input_path}")
    if input_path.suffix.lower() != ".pdf":
        raise ValueError("O arquivo de entrada deve possuir extensão .pdf.")
    if input_path.stat().st_size == 0:
        raise ValueError("O PDF de entrada está vazio.")

    schema = _load_schema(state["schema_path"])
    pages: list[str] = []
    with fitz.open(input_path) as document:
        if len(document) == 0:
            raise ValueError("O PDF não possui páginas.")
        for page in document:
            # JPEG base64 permite ao agente multimodal interpretar texto e tabelas.
            pixmap = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            pages.append(base64.b64encode(pixmap.tobytes("jpeg")).decode("ascii"))

    return {**state, "schema": schema, "pages": pages}


def _schema_description(schema: dict[str, Any]) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=2)


def extracao(state: PipelineState) -> PipelineState:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY não configurada.")

    model = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-20250805")
    client = Anthropic(api_key=api_key)

    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "Extraia todos os registros deste PDF. Retorne somente JSON válido no formato "
                '{"records": [{"campo": "valor"}]}. Não invente dados; use null quando o '
                "valor não estiver presente. O schema de saída é:\n"
                + _schema_description(state["schema"])
            ),
        }
    ]
    # Adiciona as imagens no formato esperado pela API Anthropic
    content.extend(
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": page,
            },
        }
        for page in state["pages"]
    )

    response = client.messages.create(
        model=model,
        max_tokens=4096,
        system="Você é um agente de extração de dados rigoroso. Retorne sempre respostas em formato JSON válido.",
        messages=[
            {"role": "user", "content": content},
        ],
    )
    payload = json.loads(response.content[0].text or "{}")
    records = payload.get("records")
    if not isinstance(records, list):
        raise ValueError("A resposta do modelo não contém uma lista 'records'.")
    return {**state, "records": records, "extraction_errors": []}


def _coerce(value: Any, expected: str) -> tuple[Any, str | None]:
    if value is None or value == "":
        return value, None
    if expected == "string":
        return str(value), None
    if expected == "number":
        try:
            return float(str(value).replace(",", ".")), None
        except ValueError:
            return value, "deve ser numérico"
    if expected == "integer":
        try:
            return int(value), None
        except (TypeError, ValueError):
            return value, "deve ser inteiro"
    if expected == "boolean" and not isinstance(value, bool):
        return value, "deve ser booleano"
    return value, None


def _digits(value: Any) -> str:
    return "".join(character for character in str(value or "") if character.isdigit())


def validacao(state: PipelineState) -> PipelineState:
    errors: list[str] = []
    columns = state["schema"]["columns"]
    names = [column["name"] for column in columns]
    normalized: list[dict[str, Any]] = []

    for index, record in enumerate(state.get("records", []), start=1):
        if not isinstance(record, dict):
            errors.append(f"Registro {index}: formato inválido.")
            continue
        normalized_record: dict[str, Any] = {}
        for column in columns:
            name, expected = column["name"], column["type"]
            value, coercion_error = _coerce(record.get(name), expected)
            normalized_record[name] = value
            if column.get("required") and (value is None or value == ""):
                errors.append(f"Registro {index}, campo '{name}': obrigatório.")
            if coercion_error:
                errors.append(f"Registro {index}, campo '{name}': {coercion_error}.")
        extras = set(record) - set(names)
        if extras:
            errors.append(f"Registro {index}: campos não previstos: {sorted(extras)}.")
        normalized.append(normalized_record)

    if not normalized:
        errors.append("Nenhum registro foi extraído.")
    expected_cpf = state.get("expected_cpf")
    if expected_cpf and normalized:
        extracted_cpfs = {_digits(record.get("cpf_cliente")) for record in normalized}
        if _digits(expected_cpf) not in extracted_cpfs:
            errors.append("CPF informado na requisição não corresponde ao CPF extraído do contrato.")
    return {
        **state,
        "records": normalized,
        "validation_errors": errors,
        "requires_human_review": bool(errors),
    }


def publicacao(state: PipelineState) -> PipelineState:
    output_dir = Path(state.get("output_dir", "docOut"))
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(state["input_path"]).stem
    timestamp = _timestamp()
    suffix = "_REVIEW_REQUIRED" if state.get("requires_human_review") else ""
    csv_path = output_dir / f"{stem}_{timestamp}{suffix}.csv"
    report_path = output_dir / f"{stem}_{timestamp}{suffix}_validation_report.json"
    fieldnames = [column["name"] for column in state["schema"]["columns"]]

    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(state.get("records", []))
    report = {
        "requires_human_review": state.get("requires_human_review", False),
        "errors": state.get("validation_errors", []),
        "records": len(state.get("records", [])),
    }
    with report_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
    return {**state, "output_csv": str(csv_path), "validation_report": str(report_path)}
