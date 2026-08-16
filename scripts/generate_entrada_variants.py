from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


BASE_DIR = Path(__file__).parents[1]
OUTPUT_DIR = BASE_DIR / "docIn"

CONTRACTS = [
    {"id": "EC-2026-000185", "name": "Rafael Almeida Santos", "cpf": "215.638.470-09", "date": "18/08/2026", "final": "18/08/2030", "value": "R$ 12.400,00", "installments": "48 parcelas mensais", "installment": "R$ 413,33", "rate": "1,59% ao mes"},
    {"id": "EC-2026-000186", "name": "Juliana Ferreira Lima", "cpf": "527.914.830-42", "date": "21/08/2026", "final": "21/08/2031", "value": "R$ 26.800,00", "installments": "60 parcelas mensais", "installment": "R$ 446,67", "rate": "1,62% ao mes"},
    {"id": "EC-2026-000187", "name": "Carlos Eduardo Martins", "cpf": "063.481.920-17", "date": "25/08/2026", "final": "25/08/2030", "value": "R$ 9.750,00", "installments": "48 parcelas mensais", "installment": "R$ 325,00", "rate": "1,55% ao mes"},
    {"id": "EC-2026-000188", "name": "Beatriz Rodrigues Costa", "cpf": "846.205.710-63", "date": "29/08/2026", "final": "29/08/2032", "value": "R$ 34.500,00", "installments": "72 parcelas mensais", "installment": "R$ 479,17", "rate": "1,68% ao mes"},
    {"id": "EC-2026-000189", "name": "Andre Luiz Barbosa", "cpf": "391.762.540-28", "date": "02/09/2026", "final": "02/09/2031", "value": "R$ 21.300,00", "installments": "60 parcelas mensais", "installment": "R$ 355,00", "rate": "1,61% ao mes"},
    {"id": "EC-2026-000190", "name": "Patricia Gomes Ribeiro", "cpf": "174.930.680-55", "date": "08/09/2026", "final": "08/09/2030", "value": "R$ 15.600,00", "installments": "48 parcelas mensais", "installment": "R$ 520,00", "rate": "1,57% ao mes"},
    {"id": "EC-2026-000191", "name": "Marcelo Henrique Dias", "cpf": "708.254.190-31", "date": "14/09/2026", "final": "14/09/2032", "value": "R$ 42.000,00", "installments": "72 parcelas mensais", "installment": "R$ 583,33", "rate": "1,70% ao mes"},
    {"id": "EC-2026-000192", "name": "Luciana Alves Moura", "cpf": "452.817.360-74", "date": "19/09/2026", "final": "19/09/2031", "value": "R$ 18.900,00", "installments": "60 parcelas mensais", "installment": "R$ 315,00", "rate": "1,60% ao mes"},
    {"id": "EC-2026-000193", "name": "Fernando Oliveira Nunes", "cpf": "930.146.520-08", "date": "26/09/2026", "final": "26/09/2030", "value": "R$ 7.200,00", "installments": "48 parcelas mensais", "installment": "R$ 240,00", "rate": "1,52% ao mes"},
]


def build_contract(data: dict[str, str], output: Path) -> None:
    navy = colors.HexColor("#17324D")
    blue = colors.HexColor("#2A6F97")
    light_blue = colors.HexColor("#EAF3F8")
    gray = colors.HexColor("#5D6872")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("TitleCustom", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=navy, alignment=TA_CENTER, spaceAfter=3))
    styles.add(ParagraphStyle("Subtitle", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, leading=11, textColor=gray, alignment=TA_CENTER, spaceAfter=12))
    styles.add(ParagraphStyle("Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=navy, spaceBefore=8, spaceAfter=6))
    styles.add(ParagraphStyle("BodyCustom", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.2, leading=14, textColor=colors.HexColor("#202B33"), alignment=TA_LEFT, spaceAfter=6))
    styles.add(ParagraphStyle("Small", parent=styles["BodyText"], fontName="Helvetica", fontSize=7.5, leading=10, textColor=gray))
    styles.add(ParagraphStyle("CellLabel", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.7, leading=10, textColor=gray))
    styles.add(ParagraphStyle("CellValue", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=navy))

    def cell(label: str, value: str) -> list[Paragraph]:
        return [Paragraph(label.upper(), styles["CellLabel"]), Spacer(1, 2), Paragraph(value, styles["CellValue"])]

    def boxed(table: Table, background: colors.Color) -> Table:
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), background),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#B7D2E0")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B7D2E0")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))
        return table

    story = [
        Paragraph("CONTRATO DE EMPRESTIMO CONSIGNADO", styles["TitleCustom"]),
        Paragraph("Documento demonstrativo para processamento de dados - sem validade juridica", styles["Subtitle"]),
        HRFlowable(width="100%", thickness=1.2, color=blue, spaceAfter=10),
        Paragraph("1. IDENTIFICACAO DO CONTRATO", styles["Section"]),
        boxed(Table([[cell("Numero do contrato", data["id"]), cell("Data do contrato", data["date"])], [cell("Data final", data["final"]), cell("Valor de contrato", data["value"])]], colWidths=[87 * mm, 87 * mm], rowHeights=[23 * mm, 23 * mm]), light_blue),
        Paragraph("2. IDENTIFICACAO DO CLIENTE", styles["Section"]),
        boxed(Table([[cell("Nome do cliente", data["name"]), cell("CPF do cliente", data["cpf"])]], colWidths=[87 * mm, 87 * mm], rowHeights=[23 * mm]), colors.white),
        Paragraph("3. OBJETO DA CONTRATACAO", styles["Section"]),
        Paragraph("A instituicao financeira concede ao cliente, mediante desconto em folha de pagamento ou beneficio, um emprestimo consignado no valor indicado neste contrato. As parcelas serao descontadas conforme as condicoes estabelecidas e os limites legais aplicaveis.", styles["BodyCustom"]),
    ]
    terms = Table([["Modalidade", "Emprestimo pessoal consignado"], ["Quantidade de parcelas", data["installments"]], ["Valor da parcela", data["installment"]], ["Forma de pagamento", "Desconto consignado em folha"], ["Taxa nominal mensal", data["rate"]]], colWidths=[55 * mm, 119 * mm])
    terms.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), light_blue), ("TEXTCOLOR", (0, 0), (0, -1), navy),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"), ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.7), ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B7D2E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [terms, Paragraph("4. DECLARACAO", styles["Section"]), Paragraph("O cliente declara ter recebido informacoes claras sobre o custo, o prazo e a forma de pagamento da operacao. Este documento e um exemplo ficticio criado exclusivamente para demonstracao do pipeline de extracao de dados e nao representa uma oferta ou contratacao real.", styles["BodyCustom"]), Spacer(1, 10)]
    signatures = Table([["__________________________________", "__________________________________"], ["Cliente", "Instituicao financeira"], [data["name"], "Financeira Exemplo S.A."]], colWidths=[87 * mm, 87 * mm])
    signatures.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTNAME", (0, 0), (-1, 0), "Helvetica"), ("FONTNAME", (0, 1), (-1, 2), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8), ("TEXTCOLOR", (0, 1), (-1, 1), navy), ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    story += [signatures, Spacer(1, 9), HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#B7D2E0")), Spacer(1, 5), Paragraph("EXEMPLO FICTICIO | Gerado para teste do pipeline ETL PDF -> CSV", styles["Small"])]
    SimpleDocTemplate(str(output), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=f"Contrato {data['id']}", author="Pipeline ETL PDF -> CSV").build(story)


if __name__ == "__main__":
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for contract in CONTRACTS:
        output = OUTPUT_DIR / f"{contract['id']}-entrada.pdf"
        build_contract(contract, output)
        print(output)
