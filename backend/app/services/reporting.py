import csv
from datetime import datetime, timezone
import io
from typing import Any, List, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_csv_bytes(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow(["" if v is None else v for v in r])
    return buf.getvalue().encode("utf-8-sig")


def build_pdf_bytes(title: str, subtitle: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NirTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#111827"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "NirSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#6B7280"),
        spaceAfter=12,
    )

    elements: List[Any] = [
        Paragraph(f"NIRMAANOPS — {title}", title_style),
        Paragraph(f"{subtitle} | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", sub_style),
    ]

    table_data = [list(headers)] + [[str(v) if v is not None else "-" for v in r] for r in rows]
    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#F97316")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tbl)
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Confidential — Internal Construction Operations Report", sub_style))
    doc.build(elements)
    return buf.getvalue()
