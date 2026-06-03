# reports/generate_reports.py
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from openpyxl import Workbook
from openpyxl.styles import (Font, PatternFill, Alignment,
                              Border, Side)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer)
from reportlab.lib.units import inch
from datetime import datetime
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

# ── helpers ──────────────────────────────────────────────
def get_kpis():
    return pd.read_sql("""
        SELECT
            ROUND(SUM(total_amount)::numeric,2)  AS total_revenue,
            COUNT(DISTINCT invoice_no)           AS total_orders,
            COUNT(DISTINCT customer_id)          AS total_customers,
            ROUND(AVG(total_amount)::numeric,2)  AS avg_order_value
        FROM transactions WHERE is_cancelled=FALSE
    """, engine)

def get_monthly_revenue():
    return pd.read_sql("""
        SELECT TO_CHAR(DATE_TRUNC('month',invoice_date),'YYYY-MM') AS month,
               ROUND(SUM(total_amount)::numeric,2) AS revenue
        FROM transactions WHERE is_cancelled=FALSE
        GROUP BY 1 ORDER BY 1
    """, engine)

def get_top_products():
    return pd.read_sql("""
        SELECT t.stock_code, p.description,
               ROUND(SUM(t.total_amount)::numeric,2) AS revenue,
               SUM(t.quantity) AS units_sold
        FROM transactions t
        JOIN products p ON t.stock_code=p.stock_code
        WHERE t.is_cancelled=FALSE
        GROUP BY t.stock_code,p.description
        ORDER BY revenue DESC LIMIT 10
    """, engine)

def get_fraud_summary():
    return pd.read_sql("""
        SELECT invoice_no, customer_id,
               ROUND(total_amount::numeric,2) AS total_amount,
               ROUND(anomaly_score::numeric,6) AS anomaly_score
        FROM fraud_flags
        ORDER BY total_amount DESC LIMIT 20
    """, engine)

# ── Excel ─────────────────────────────────────────────────
def generate_excel_report():
    print("Generating Excel report...")
    wb = Workbook()

    header_font    = Font(bold=True, color="FFFFFF", size=12)
    header_fill    = PatternFill("solid", fgColor="1F4E79")
    subheader_fill = PatternFill("solid", fgColor="2E75B6")
    alt_fill       = PatternFill("solid", fgColor="DEEAF1")
    center         = Alignment(horizontal="center", vertical="center")
    thin           = Side(style="thin", color="BFBFBF")
    border         = Border(left=thin, right=thin, top=thin, bottom=thin)

    def style_header(ws, row, col_count, title, fill=header_fill):
        cell = ws.cell(row=row, column=1, value=title)
        cell.font      = Font(bold=True, color="FFFFFF", size=14)
        cell.fill      = fill
        cell.alignment = center
        ws.merge_cells(start_row=row, start_column=1,
                       end_row=row, end_column=col_count)

    def write_df(ws, df, start_row):
        for ci, col in enumerate(df.columns, 1):
            c = ws.cell(row=start_row, column=ci, value=str(col).upper())
            c.font = header_font; c.fill = subheader_fill
            c.alignment = center; c.border = border
        for ri, (_, row) in enumerate(df.iterrows(), start_row+1):
            fill = alt_fill if ri % 2 == 0 else PatternFill()
            for ci, val in enumerate(row, 1):
                c = ws.cell(row=ri, column=ci,
                            value=float(val) if isinstance(val, (np.integer, np.floating))
                            else val)
                c.fill = fill; c.alignment = center; c.border = border
        for ci in range(1, len(df.columns)+1):
            ws.column_dimensions[get_column_letter(ci)].width = 20

    # Sheet 1 – KPIs
    ws1 = wb.active; ws1.title = "KPI Overview"
    ws1.row_dimensions[1].height = 30
    kpis = get_kpis()
    style_header(ws1, 1, 4, "Business KPI Overview")
    write_df(ws1, kpis, 3)

    # Sheet 2 – Monthly Revenue
    ws2 = wb.create_sheet("Monthly Revenue")
    monthly = get_monthly_revenue()
    style_header(ws2, 1, 2, "Monthly Revenue Trend")
    write_df(ws2, monthly, 3)
    chart = BarChart()
    chart.title = "Monthly Revenue"
    chart.y_axis.title = "Revenue"
    chart.x_axis.title = "Month"
    data = Reference(ws2, min_col=2, min_row=3,
                     max_row=3+len(monthly))
    cats = Reference(ws2, min_col=1, min_row=4,
                     max_row=3+len(monthly))
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.shape = 4
    ws2.add_chart(chart, "D3")

    # Sheet 3 – Top Products
    ws3 = wb.create_sheet("Top Products")
    products = get_top_products()
    style_header(ws3, 1, 4, "Top 10 Products by Revenue")
    write_df(ws3, products, 3)

    # Sheet 4 – Fraud Flags
    ws4 = wb.create_sheet("Fraud Flags")
    fraud = get_fraud_summary()
    style_header(ws4, 1, 4, "Fraud Detection Results",
                 PatternFill("solid", fgColor="C00000"))
    write_df(ws4, fraud, 3)

    path = "reports/business_report.xlsx"
    wb.save(path)
    print(f"  Excel report saved → {path}")

# ── PDF ───────────────────────────────────────────────────
def generate_pdf_report():
    print("Generating PDF report...")
    path = "reports/business_report.pdf"
    doc  = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = getSampleStyleSheet()
    story  = []

    title_style = ParagraphStyle("title", parent=styles["Title"],
                                 fontSize=22, textColor=colors.HexColor("#1F4E79"),
                                 spaceAfter=6)
    h2_style    = ParagraphStyle("h2", parent=styles["Heading2"],
                                 fontSize=14, textColor=colors.HexColor("#2E75B6"),
                                 spaceBefore=16, spaceAfter=6)

    def df_to_table(df, col_widths=None):
        data = [list(df.columns)] + df.values.tolist()
        t = Table(data, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#1F4E79")),
            ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
            ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",    (0,0), (-1,-1), 9),
            ("ALIGN",       (0,0), (-1,-1), "CENTER"),
            ("ROWBACKGROUNDS", (0,1), (-1,-1),
             [colors.HexColor("#DEEAF1"), colors.white]),
            ("GRID",        (0,0), (-1,-1), 0.5, colors.grey),
            ("TOPPADDING",  (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",(0,0),(-1,-1), 4),
        ]))
        return t

    # Title
    story.append(Paragraph("BI & Fraud Analytics Report", title_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        styles["Normal"]))
    story.append(Spacer(1, 0.2*inch))

    # KPIs
    story.append(Paragraph("Business KPIs", h2_style))
    kpis = get_kpis()
    story.append(df_to_table(kpis))
    story.append(Spacer(1, 0.15*inch))

    # Monthly Revenue
    story.append(Paragraph("Monthly Revenue Trend", h2_style))
    monthly = get_monthly_revenue()
    story.append(df_to_table(monthly, col_widths=[2.5*inch, 2.5*inch]))
    story.append(Spacer(1, 0.15*inch))

    # Top Products
    story.append(Paragraph("Top 10 Products", h2_style))
    products = get_top_products()
    story.append(df_to_table(products,
                 col_widths=[1*inch, 2.5*inch, 1.5*inch, 1*inch]))
    story.append(Spacer(1, 0.15*inch))

    # Fraud
    story.append(Paragraph("Fraud Detection Summary", h2_style))
    fraud = get_fraud_summary().head(10)
    story.append(df_to_table(fraud,
                 col_widths=[1.5*inch, 1.2*inch, 1.5*inch, 1.8*inch]))

    doc.build(story)
    print(f"  PDF report saved → {path}")

# ── main ──────────────────────────────────────────────────
if __name__ == "__main__":
    os.makedirs("reports", exist_ok=True)
    generate_excel_report()
    generate_pdf_report()
    print("\nAll reports generated in reports/ folder!")