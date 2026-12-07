import csv
import io
import logging
import os
from decimal import Decimal
from typing import List, Dict, Any
from xml.sax.saxutils import escape as xml_escape
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from app.analytics.service import is_balance_adjustment

logger = logging.getLogger("analytics-service.exporter")

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fonts")
ARIAL_PATH = os.path.join(FONT_DIR, "arial.ttf")
ARIALBD_PATH = os.path.join(FONT_DIR, "arialbd.ttf")

PDF_FONT = "Helvetica"
PDF_FONT_BOLD = "Helvetica-Bold"

try:
    if os.path.exists(ARIAL_PATH):
        pdfmetrics.registerFont(TTFont("Arial", ARIAL_PATH))
        PDF_FONT = "Arial"
    if os.path.exists(ARIALBD_PATH):
        pdfmetrics.registerFont(TTFont("Arial-Bold", ARIALBD_PATH))
        PDF_FONT_BOLD = "Arial-Bold"
except Exception as font_err:
    logger.warning("Could not load custom Unicode PDF font, falling back to Helvetica: %s", font_err)


def _safe_spreadsheet_cell(val: Any) -> str:
    """Prevent CSV / Excel formula injection when opening user notes or category names in spreadsheet editors."""
    s = str(val if val is not None else "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def _resolve_tx_labels(t: Dict[str, Any], cat_map: Dict[str, Dict[str, Any]], short: bool = False) -> tuple[str, str]:
    if is_balance_adjustment(t):
        return ("Đối soát" if short else "Đối soát số dư"), "Đối soát số dư"
    t_type = t.get("type")
    if t_type == "TRANSFER":
        return ("Chuyển" if short else "Chuyển khoản"), "Chuyển tiền nội bộ"
    cat_name = cat_map.get(t.get("category_id"), {}).get("name", "Chưa phân loại")
    if t_type == "INCOME":
        return ("Thu" if short else "Khoản Thu"), cat_name
    return ("Chi" if short else "Khoản Chi"), cat_name


class FinancialExporter:
    @staticmethod
    def export_csv(transactions: List[Dict[str, Any]], cat_map: Dict[str, Dict[str, Any]]) -> bytes:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Mã Giao Dịch", "Ngày", "Loại", "Danh Mục", "Số Tiền (VND)", "Ghi Chú", "Trạng Thái"])

        for t in transactions:
            type_label, cat_name = _resolve_tx_labels(t, cat_map, short=True)
            amt = Decimal(str(t.get("amount", 0)))
            writer.writerow([
                _safe_spreadsheet_cell(t.get("transaction_id", "")),
                _safe_spreadsheet_cell(str(t.get("transaction_date", ""))[:19]),
                type_label,
                _safe_spreadsheet_cell(cat_name),
                f"{amt:,.0f}",
                _safe_spreadsheet_cell(t.get("note", "")),
                _safe_spreadsheet_cell(t.get("status", "COMPLETED")),
            ])

        return ("\ufeff" + output.getvalue()).encode("utf-8")

    @staticmethod
    def export_excel(transactions: List[Dict[str, Any]], cat_map: Dict[str, Dict[str, Any]]) -> bytes:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Bảng Kê Thu Chi"

        headers = ["Mã Giao Dịch", "Ngày Giao Dịch", "Loại", "Danh Mục", "Số Tiền (VND)", "Ghi Chú", "Trạng Thái"]
        ws.append(headers)

        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        alignment_center = Alignment(horizontal="center", vertical="center")

        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_num)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = alignment_center

        for t in transactions:
            trans_type, cat_name = _resolve_tx_labels(t, cat_map, short=False)
            ws.append([
                _safe_spreadsheet_cell(t.get("transaction_id", "")),
                _safe_spreadsheet_cell(str(t.get("transaction_date", ""))[:19]),
                trans_type,
                _safe_spreadsheet_cell(cat_name),
                float(Decimal(str(t.get("amount", 0)))),
                _safe_spreadsheet_cell(t.get("note", "")),
                _safe_spreadsheet_cell(t.get("status", "COMPLETED")),
            ])

        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 14), 60)

        stream = io.BytesIO()
        wb.save(stream)
        return stream.getvalue()

    @staticmethod
    def export_pdf(transactions: List[Dict[str, Any]], cat_map: Dict[str, Dict[str, Any]], summary: Dict[str, Any]) -> bytes:
        stream = io.BytesIO()
        doc = SimpleDocTemplate(stream, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
        elements = []

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontName=PDF_FONT_BOLD,
            fontSize=16,
            leading=20,
            alignment=1,
            textColor=colors.HexColor("#1E3A8A"),
        )
        subtitle_style = ParagraphStyle(
            "ReportSubtitle",
            parent=styles["Normal"],
            fontName=PDF_FONT,
            fontSize=9,
            leading=13,
            alignment=1,
            textColor=colors.HexColor("#6B7280"),
        )

        elements.append(Paragraph("FINPULSE - BÁO CÁO TÀI CHÍNH CÁ NHÂN", title_style))
        elements.append(Paragraph("Bảng kê giao dịch và tổng kết dòng tiền thu chi", subtitle_style))
        elements.append(Spacer(1, 15))

        summary_data = [
            ["Tổng Thu Nhập", "Tổng Chi Tiêu", "Dòng Tiền Ròng (Surplus)", "Tỷ Lệ Tiết Kiệm"],
            [
                f"{summary.get('total_income', 0):,.0f} VND",
                f"{summary.get('total_expense', 0):,.0f} VND",
                f"{summary.get('net_cashflow', 0):,.0f} VND",
                f"{summary.get('savings_rate', 0)}%",
            ],
        ]
        summary_table = Table(summary_data, colWidths=[130, 130, 150, 120])
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("FONTNAME", (0, 0), (-1, -1), PDF_FONT_BOLD),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 20))

        pdf_max_rows = 500
        table_rows = [["Ngày", "Loại", "Danh Mục", "Số Tiền (VND)", "Ghi Chú"]]
        for t in transactions[:pdf_max_rows]:
            t_type, cat_name = _resolve_tx_labels(t, cat_map, short=True)
            table_rows.append([
                str(t.get("transaction_date", ""))[:10],
                t_type,
                cat_name[:28],
                f"{Decimal(str(t.get('amount', 0))):,.0f}",
                (t.get("note") or "")[:36],
            ])

        tx_table = Table(table_rows, colWidths=[75, 50, 125, 110, 170], repeatRows=1)
        tx_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), PDF_FONT_BOLD),
            ("FONTNAME", (0, 1), (-1, -1), PDF_FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("ALIGN", (3, 1), (3, -1), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(tx_table)

        if len(transactions) > pdf_max_rows:
            elements.append(Spacer(1, 10))
            elements.append(
                Paragraph(
                    xml_escape(
                        f"* Bản PDF hiển thị {pdf_max_rows}/{len(transactions)} giao dịch gần nhất. Vui lòng xuất Excel/CSV để tải toàn bộ bảng kê."
                    ),
                    subtitle_style,
                )
            )

        doc.build(elements)
        return stream.getvalue()
