from __future__ import annotations

from typing import Any, TypedDict


class PipelineState(TypedDict, total=False):
    input_path: str
    schema_path: str
    output_dir: str
    expected_cpf: str
    correlation_id: str  # User-provided correlation ID for tracing
    schema: dict[str, Any]
    pages: list[str]
    records: list[dict[str, Any]]
    validation_errors: list[str]
    extraction_errors: list[str]
    requires_human_review: bool
    output_csv: str
    validation_report: str
    trace_id: str
    started_at: str
    finished_at: str
    duration_ms: float
