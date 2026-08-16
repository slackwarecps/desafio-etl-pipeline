from pathlib import Path
import shutil

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


OUTPUT = Path(__file__).parents[1] / "output" / "pdf" / "contrato_emprestimo_consignado_exemplo.pdf"


def build_pdf() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Contrato de Emprestimo Consignado - Exemplo",
        author="Pipeline ETL PDF -> CSV",
    )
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

    story = [
        Paragraph("CONTRATO DE EMPRESTIMO CONSIGNADO", styles["TitleCustom"]),
        Paragraph("Documento demonstrativo para processamento de dados - sem validade juridica", styles["Subtitle"]),
        HRFlowable(width="100%", thickness=1.2, color=blue, spaceAfter=10),
        Paragraph("1. IDENTIFICACAO DO CONTRATO", styles["Section"]),
    ]
    contract_table = Table(
        [[cell("Numero do contrato", "EC-2026-000184"), cell("Data do contrato", "16/08/2026")],
         [cell("Data final", "16/08/2030"), cell("Valor de contrato", "R$ 18.750,00")]],
        colWidths=[87 * mm, 87 * mm],
        rowHeights=[23 * mm, 23 * mm],
    )
    contract_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_blue),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#B7D2E0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B7D2E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story += [contract_table, Paragraph("2. IDENTIFICACAO DO CLIENTE", styles["Section"])]
    client_table = Table(
        [[cell("Nome do cliente", "Mariana de Souza Oliveira"), cell("CPF do cliente", "384.729.150-06")]],
        colWidths=[87 * mm, 87 * mm],
        rowHeights=[23 * mm],
    )
    client_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#B7D2E0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B7D2E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story += [client_table, Paragraph("3. OBJETO DA CONTRATACAO", styles["Section"])]
    story += [Paragraph(
        "A instituicao financeira concede ao cliente, mediante desconto em folha de pagamento ou beneficio, "
        "um emprestimo consignado no valor indicado neste contrato. As parcelas serao descontadas conforme as "
        "condicoes estabelecidas e os limites legais aplicaveis.",
        styles["BodyCustom"],
    )]
    terms = Table(
        [["Modalidade", "Emprestimo pessoal consignado"],
         ["Quantidade de parcelas", "48 parcelas mensais"],
         ["Valor da parcela", "R$ 625,00"],
         ["Forma de pagamento", "Desconto consignado em folha"],
         ["Taxa nominal mensal", "1,65% ao mes"]],
        colWidths=[55 * mm, 119 * mm],
    )
    terms.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), light_blue),
        ("TEXTCOLOR", (0, 0), (0, -1), navy),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.7),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B7D2E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [terms, Paragraph("4. DECLARACAO", styles["Section"]), Paragraph(
        "O cliente declara ter recebido informacoes claras sobre o custo, o prazo e a forma de pagamento da "
        "operacao. Este documento e um exemplo ficticio criado exclusivamente para demonstracao do pipeline de "
        "extracao de dados e nao representa uma oferta ou contratacao real.",
        styles["BodyCustom"],
    ), Spacer(1, 10)]
    signatures = Table(
        [["__________________________________", "__________________________________"],
         ["Cliente", "Instituicao financeira"],
         ["Mariana de Souza Oliveira", "Financeira Exemplo S.A."]],
        colWidths=[87 * mm, 87 * mm],
    )
    signatures.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica"),
        ("FONTNAME", (0, 1), (-1, 2), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TEXTCOLOR", (0, 1), (-1, 1), navy),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
    ]))
    story += [signatures, Spacer(1, 9), HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#B7D2E0")), Spacer(1, 5), Paragraph("EXEMPLO FICTICIO | Gerado para teste do pipeline ETL PDF -> CSV", styles["Small"])]
    doc.build(story)


if __name__ == "__main__":
    build_pdf()
    shutil.copy2(OUTPUT, OUTPUT.parents[2] / "docIn" / OUTPUT.name)
    print(OUTPUT)
