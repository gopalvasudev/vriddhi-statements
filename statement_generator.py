"""
PDF statement generator for Vriddhi Statement App.

Generates account statements using ReportLab.
Adapted from acctStatement/helper_newdb.py.
"""

from datetime import datetime
from io import BytesIO
from pathlib import Path

import polars as pl
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


# Path to logo file (relative to this module)
LOGO_PATH = Path(__file__).parent / "logo.png"


def get_logo_dimensions(logo_path: Path, target_width: float = 3 * inch) -> tuple[float, float]:
    """Calculate logo dimensions maintaining aspect ratio."""
    if not logo_path.exists():
        return target_width, 0.5 * inch  # Default if no logo

    img_reader = ImageReader(str(logo_path))
    og_width, og_height = img_reader.getSize()
    target_height = float(og_height) / float(og_width) * target_width
    return target_width, target_height


def draw_header(canvas, doc, logo_path: Path = LOGO_PATH):
    """Draw logo header on page."""
    canvas.saveState()

    if logo_path.exists():
        logo_width, logo_height = get_logo_dimensions(logo_path)
        page_width, page_height = doc.pagesize
        x_centered = (page_width - logo_width) / 2.0
        top_margin = 0.3 * inch
        y_pos = page_height - top_margin - logo_height

        canvas.drawImage(
            str(logo_path),
            x_centered,
            y_pos,
            width=logo_width,
            height=logo_height,
            mask="auto",
        )

    canvas.restoreState()


def draw_footer(canvas, doc):
    """Draw page number footer."""
    canvas.saveState()
    page_num_text = f"Page {canvas.getPageNumber()}"
    page_width, _ = doc.pagesize
    canvas.setFont("Helvetica", 8)
    canvas.drawCentredString(page_width / 2.0, 0.5 * inch, page_num_text)
    canvas.restoreState()


def pl_rlab_get_col_widths(df: pl.DataFrame, total_width: float) -> list:
    """
    Calculate column widths based on content length.

    Copied from acctStatement/helper_newdb.py.
    """
    x = list(df.with_columns(pl.all().str.len_chars().max()).row(0))
    x = [i + 20 for i in x]
    return [i * total_width / sum(x) for i in x]


def gen_acct_stmt_tables(
    user_info: dict,
    account_number: str,
    transactions: pl.DataFrame,
    p_style_left: ParagraphStyle,
    p_style_ctr: ParagraphStyle,
    table_width: float,
    table_style: TableStyle,
) -> tuple[Table, Table]:
    """
    Generate member info and transactions tables for a single account.

    Adapted from acctStatement/helper_newdb.py genAcctStmtTables().
    """
    # === Member info table ===
    # Headers
    mem_headers = ["Account number", "Account holder", "Address", "Branch", "Member number"]
    a = [f"<b>{h}</b>" for h in mem_headers]

    # Values
    b = [
        account_number,
        user_info.get("MemName") or "",
        user_info.get("Address") or "",
        user_info.get("BranchName") or "",
        user_info.get("MemNum") or "",
    ]

    mem_acct_table = pl.DataFrame([a, b])
    mem_acct_table = mem_acct_table.with_columns(pl.all().fill_null(""))

    # Create ReportLab table
    rl_mem_table_data = mem_acct_table.to_numpy().tolist()
    rl_mem_table_data = [[Paragraph(cell, p_style_left) for cell in row] for row in rl_mem_table_data]
    rl_mem_table = Table(
        rl_mem_table_data,
        colWidths=pl_rlab_get_col_widths(mem_acct_table, table_width),
        style=table_style,
    )

    # === Transactions table ===
    tr_headers = ["Date", "Transaction type", "CRDR", "Amount", "Balance"]
    tr_fields = ["Date", "TransTypeName", "CRDR", "Amount", "Balance"]

    # Filter to available columns
    available_fields = [f for f in tr_fields if f in transactions.columns]
    available_headers = [tr_headers[i] for i, f in enumerate(tr_fields) if f in transactions.columns]

    # Format transaction data
    tr = transactions.select(available_fields).with_columns(
        pl.all().cast(pl.String).fill_null("")
    )

    tr_headers_bold = [f"<b>{h}</b>" for h in available_headers]
    rl_trans_table_data = [tr_headers_bold] + tr.to_numpy().tolist()
    rl_trans_table_data = [[Paragraph(cell, p_style_ctr) for cell in row] for row in rl_trans_table_data]
    rl_trans_table = Table(
        rl_trans_table_data,
        colWidths=pl_rlab_get_col_widths(tr, table_width),
        style=table_style,
        repeatRows=1,
    )

    return rl_mem_table, rl_trans_table


def generate_member_statement(
    user_info: dict,
    accounts: list[str],
    transactions_by_account: dict[str, pl.DataFrame],
    logo_path: Path = LOGO_PATH,
) -> BytesIO:
    """
    Generate a PDF statement for a member with all their accounts.

    Adapted from acctStatement/helper_newdb.py genAcctStmt().
    """
    buffer = BytesIO()
    doc = BaseDocTemplate(buffer, pagesize=A4)

    # Frame setup
    frame = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height - 10,
        id="normal",
    )
    table_width = doc.width

    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["h1"], alignment=1)
    subtitle_style = ParagraphStyle(
        "subtitle", parent=styles["Normal"], alignment=1, fontName="Helvetica", fontSize=8
    )
    p_style_left = ParagraphStyle(
        "user_info", parent=styles["Normal"], fontSize=9, wordWrap="CJK", alignment=TA_LEFT
    )
    p_style_ctr = ParagraphStyle(
        "trans_info", parent=styles["Normal"], fontSize=9, wordWrap="CJK", alignment=TA_CENTER
    )
    table_style = TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ])

    # Page templates
    def header_func(canvas, doc):
        draw_header(canvas, doc, logo_path)

    first_page = PageTemplate(id="first", frames=[frame], onPage=header_func, onPageEnd=draw_footer)
    later_pages = PageTemplate(id="later", frames=[frame], onPage=header_func, onPageEnd=draw_footer)
    doc.addPageTemplates([first_page, later_pages])

    # Build story
    story = []
    date_today = datetime.today().strftime("%Y-%m-%d")
    report_header = "Account Statement"
    report_subtitle = f"Generated on {date_today}"

    for account_number in accounts:
        transactions = transactions_by_account.get(account_number)
        if transactions is None or transactions.is_empty():
            continue

        # Generate tables
        rl_mem_table, rl_trans_table = gen_acct_stmt_tables(
            user_info,
            account_number,
            transactions,
            p_style_left,
            p_style_ctr,
            table_width,
            table_style,
        )

        # Add to story
        story.append(Paragraph(report_header, title_style))
        story.append(Paragraph(report_subtitle, subtitle_style))
        story.append(Spacer(1, 10))
        story.append(rl_mem_table)
        story.append(Spacer(1, 20))
        story.append(NextPageTemplate("later"))
        story.append(rl_trans_table)
        story.append(PageBreak())

    if story:
        doc.build(story)

    return buffer


def generate_single_account_statement(
    user_info: dict,
    account_number: str,
    transactions: pl.DataFrame,
    logo_path: Path = LOGO_PATH,
) -> BytesIO:
    """Generate a PDF statement for a single account."""
    return generate_member_statement(
        user_info=user_info,
        accounts=[account_number],
        transactions_by_account={account_number: transactions},
        logo_path=logo_path,
    )
