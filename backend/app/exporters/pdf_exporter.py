from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from fpdf import FPDF

from app.models import Product

_HEADER_FILL = (30, 64, 175)
_ZEBRA_FILL = (241, 245, 249)
_COLUMNS = (("Product", 70), ("Category", 40), ("Qty", 20), ("Unit price", 30), ("Value", 30))


def format_money(value: Decimal, currency: str) -> str:
    return f"{currency} {value:,.2f}"


def stock_to_pdf(products: Sequence[Product], *, currency: str, generated_at: datetime) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Stock report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Generated at {generated_at:%Y-%m-%d %H:%M %Z}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    def header() -> None:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(*_HEADER_FILL)
        pdf.set_text_color(255, 255, 255)
        for title, width in _COLUMNS:
            pdf.cell(width, 8, title, border=1, fill=True, align="C")
        pdf.ln()
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "", 10)

    header()
    total = Decimal("0")
    for index, product in enumerate(products):
        if pdf.will_page_break(8):
            pdf.add_page()
            header()
        pdf.set_fill_color(*(_ZEBRA_FILL if index % 2 else (255, 255, 255)))
        values = (
            product.name[:38],
            product.category[:20],
            str(product.quantity),
            format_money(product.unit_price, currency),
            format_money(product.stock_value, currency),
        )
        for (_, width), value in zip(_COLUMNS, values, strict=True):
            align = "L" if width >= 40 else "R"
            pdf.cell(width, 8, value, border=1, fill=True, align=align)
        pdf.ln()
        total += product.stock_value

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(sum(w for _, w in _COLUMNS[:-1]), 8, "Total stock value", border=1, align="R")
    pdf.cell(_COLUMNS[-1][1], 8, format_money(total, currency), border=1, align="R")

    return bytes(pdf.output())
