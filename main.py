from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

from src.graph import pipeline


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Extrai dados de PDF e exporta CSV.")
    parser.add_argument("--input", default=os.getenv("INPUT_PDF", "docIn/entrada.pdf"))
    parser.add_argument("--schema", default=os.getenv("SCHEMA_PATH", "schemas/output_schema.json"))
    parser.add_argument("--output-dir", default="docOut")
    args = parser.parse_args()
    result = pipeline.invoke({
        "input_path": args.input,
        "schema_path": args.schema,
        "output_dir": args.output_dir,
    })
    print(f"CSV: {result['output_csv']}")
    print(f"Relatório: {result['validation_report']}")
    print(f"Revisão humana: {'sim' if result['requires_human_review'] else 'não'}")


if __name__ == "__main__":
    main()

