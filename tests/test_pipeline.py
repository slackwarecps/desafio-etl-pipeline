from pathlib import Path

import fitz

from src.agents import ingestao, publicacao, validacao


def make_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Nome: Ana\nDocumento: 123\nValor: 10,50")
    document.save(path)
    document.close()


def schema_path() -> str:
    return str(Path(__file__).parents[1] / "schemas/output_schema.json")


def test_ingestao_ler_pdf_e_schema(tmp_path):
    pdf = tmp_path / "entrada.pdf"
    make_pdf(pdf)
    result = ingestao({"input_path": str(pdf), "schema_path": schema_path()})
    assert len(result["pages"]) == 1
    assert result["schema"]["columns"][0]["name"] == "nome"


def test_validacao_cria_flag_de_revisao():
    result = validacao({
        "schema": {"columns": [{"name": "nome", "type": "string", "required": True}]},
        "records": [{"nome": ""}],
    })
    assert result["requires_human_review"] is True
    assert result["validation_errors"]


def test_publicacao_gera_csv_e_relatorio(tmp_path):
    result = publicacao({
        "input_path": "entrada.pdf",
        "output_dir": str(tmp_path),
        "schema": {"columns": [{"name": "nome", "type": "string", "required": True}]},
        "records": [{"nome": "Ana"}],
        "validation_errors": [],
        "requires_human_review": False,
    })
    assert Path(result["output_csv"]).exists()
    assert Path(result["validation_report"]).exists()
    assert Path(result["output_csv"]).read_text(encoding="utf-8-sig").startswith("nome")
