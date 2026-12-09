from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from core.models import SiteConfiguration


def generate_order_invoice_pdf(order):
    """Generate a branded KALIA DORI PDF invoice for an Order."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KDTitle", parent=styles["Heading1"], fontSize=20, textColor=colors.HexColor("#1C1917")
    )
    muted_style = ParagraphStyle(
        "KDMuted", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#57534E")
    )

    config = SiteConfiguration.get_active()
    elements = []

    elements.append(Paragraph("KALIA DORI", title_style))
    elements.append(Paragraph(f"{config.tagline_en} · {config.atelier_address}", muted_style))
    if config.gstin:
        elements.append(Paragraph(f"GSTIN: {config.gstin}", muted_style))
    elements.append(Spacer(1, 10 * mm))

    elements.append(Paragraph(f"<b>TAX / ORDER INVOICE</b> — {order.order_number}", styles["Heading3"]))
    elements.append(
        Paragraph(
            f"Date: {order.created_at.strftime('%d %b %Y, %I:%M %p')} &nbsp;|&nbsp; "
            f"Status: {order.get_status_display()} &nbsp;|&nbsp; "
            f"Payment: {order.get_payment_method_display()} ({order.get_payment_status_display()})",
            muted_style,
        )
    )
    elements.append(Spacer(1, 6 * mm))

    addr_data = [
        ["Shipping Address", "Billing Address"],
        [
            f"{order.shipping_full_name}\n{order.shipping_address_line_1}\n"
            f"{order.shipping_city}, {order.shipping_state} - {order.shipping_pincode}\n"
            f"Phone: {order.shipping_phone}",
            f"{order.billing_full_name}\n{order.billing_address_line_1}\n"
            f"{order.billing_city}, {order.billing_state} - {order.billing_pincode}",
        ],
    ]
    addr_table = Table(addr_data, colWidths=[85 * mm, 85 * mm])
    addr_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F0E8D8")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D6C7A9")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(addr_table)
    elements.append(Spacer(1, 8 * mm))

    rows = [["Item", "Variant / SKU", "Qty", "Unit Price", "Line Total"]]
    for item in order.items.all():
        rows.append(
            [
                item.product_name,
                f"{item.variant_label} ({item.sku})",
                str(item.quantity),
                f"INR {item.unit_price:,.2f}",
                f"INR {item.line_total:,.2f}",
            ]
        )

    rows.append(["", "", "", "Subtotal", f"INR {order.subtotal:,.2f}"])
    if order.discount_amount > 0:
        rows.append(["", "", "", f"Discount ({order.coupon_code})", f"-INR {order.discount_amount:,.2f}"])
    rows.append(["", "", "", "Shipping", f"INR {order.shipping_charge:,.2f}"])
    if order.cod_charge > 0:
        rows.append(["", "", "", "COD Fee", f"INR {order.cod_charge:,.2f}"])
    rows.append(["", "", "", "Grand Total", f"INR {order.total_amount:,.2f}"])

    item_table = Table(rows, colWidths=[62 * mm, 46 * mm, 14 * mm, 24 * mm, 24 * mm])
    item_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1C1917")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FAF7F0")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -len(order.items.all()) - 1), 0.5, colors.HexColor("#E2D8C5")),
                ("LINEABOVE", (3, -1), (-1, -1), 1, colors.HexColor("#B8860B")),
                ("FONTNAME", (3, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(item_table)
    elements.append(Spacer(1, 10 * mm))
    elements.append(
        Paragraph(
            "Thank you for supporting Puri heritage artisans. For concierge support: "
            f"{config.support_email} | {config.support_phone}",
            muted_style,
        )
    )

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
