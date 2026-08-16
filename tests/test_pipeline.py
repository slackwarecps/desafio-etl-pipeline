import json
from pathlib import Path

from src.agents import ingestao, publicacao, validacao


def schema_path() -> str:
    return str(Path(__file__).parents[1] / "schemas/output_schema.json")


def first_document_path() -> str:
    return str(Path(__file__).parents[1] / "docIn/EC-2026-000185-entrada.pdf")


def load_schema() -> dict:
    with Path(schema_path()).open(encoding="utf-8") as file:
        return json.load(file)


def test_ingestao_ler_primeiro_documento_e_schema():
    result = ingestao({"input_path": first_document_path(), "schema_path": schema_path()})
    assert len(result["pages"]) == 1
    assert result["schema"]["columns"][0]["name"] == "cpf_cliente"


def test_validacao_cria_flag_de_revisao():
    result = validacao({
        "schema": load_schema(),
        "records": [{
            "numero_contrato": "EC-2026-000185",
            "nome_cliente": "Rafael Almeida Santos",
            "data_contrato": "18/08/2026",
            "data_final": "18/08/2030",
            "valor_contrato": 12400,
        }],
    })
    assert result["requires_human_review"] is True
    assert result["validation_errors"]


def test_publicacao_gera_csv_e_relatorio(tmp_path):
    result = publicacao({
        "input_path": first_document_path(),
        "output_dir": str(tmp_path),
        "schema": load_schema(),
        "records": [{
            "cpf_cliente": "215.638.470-09",
            "numero_contrato": "EC-2026-000185",
            "nome_cliente": "Rafael Almeida Santos",
            "data_contrato": "18/08/2026",
            "data_final": "18/08/2030",
            "valor_contrato": 12400,
        }],
        "validation_errors": [],
        "requires_human_review": False,
    })
    assert Path(result["output_csv"]).exists()
    assert Path(result["validation_report"]).exists()
    assert Path(result["output_csv"]).read_text(encoding="utf-8-sig").startswith("cpf_cliente")
