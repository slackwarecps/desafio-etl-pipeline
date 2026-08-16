# Pipeline ETL PDF → CSV com LangGraph

Pipeline de extração coordenado por quatro agentes: ingestão, extração multimodal, validação e publicação.

## Estrutura

- `docIn/`: coloque aqui o PDF de entrada.
- `docOut/`: CSV e relatório JSON gerados.
- `schemas/output_schema.json`: colunas e tipos esperados.

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configure `ANTHROPIC_API_KEY` no `.env`. O modelo padrão é `claude-opus-5-20250805` e pode ser alterado em `ANTHROPIC_MODEL`.

## Execução

O projeto inclui um contrato fictício em `docIn/contrato_emprestimo_consignado_exemplo.pdf`.

```bash
python main.py --input docIn/entrada.pdf
```

O grafo executa `ingestao -> extracao -> validacao -> publicacao`. Quando houver inconsistências, o CSV recebe o sufixo `_REVIEW_REQUIRED` e um relatório JSON informa os erros para revisão humana.

## Testes

```bash
pytest -q
```
