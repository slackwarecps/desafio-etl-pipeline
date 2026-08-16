from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

from src.graph import invoke_pipeline


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Extrai dados de PDF e exporta CSV.")
    parser.add_argument("--input", default=os.getenv("INPUT_PDF", "docIn/entrada.pdf"))
    parser.add_argument("--schema", default=os.getenv("SCHEMA_PATH", "schemas/output_schema.json"))
    parser.add_argument("--output-dir", default="docOut")
    parser.add_argument("--correlation-id", default="", help="Correlation ID para rastreamento")
    args = parser.parse_args()
    result = invoke_pipeline({
        "input_path": args.input,
        "schema_path": args.schema,
        "output_dir": args.output_dir,
        "correlation_id": args.correlation_id,
    })
    print(f"CSV: {result['output_csv']}")
    print(f"Relatório: {result['validation_report']}")
    print(f"Revisão humana: {'sim' if result['requires_human_review'] else 'não'}")
    print(f"Trace ID: {result['trace_id']}")
    if result.get("correlation_id"):
        print(f"Correlation ID: {result['correlation_id']}")
    print(f"Início: {result['started_at']}")
    print(f"Fim: {result['finished_at']}")
    print(f"Duração: {result['duration_ms']} ms")


if __name__ == "__main__":
    main()
