"""PDF quotation document generator using ReportLab."""

from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


NAVY = colors.HexColor('#0F2942')
ACCENT_GREEN = colors.HexColor('#198754')
LIGHT_BG = colors.HexColor('#F4F6F9')
BORDER_GREY = colors.HexColor('#D8E0E8')


def _get_pdf_styles():
    styles = getSampleStyleSheet()
    return {
        'title': ParagraphStyle(
            'QuotationTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=NAVY,
            spaceAfter=2,
        ),
        'subtitle': ParagraphStyle(
            'QuotationSubtitle',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#5A6872'),
        ),
        'section': ParagraphStyle(
            'SectionHeading',
            parent=styles['Heading3'],
            fontSize=10,
            textColor=NAVY,
            spaceBefore=8,
            spaceAfter=4,
        ),
        'normal_small': ParagraphStyle(
            'NormalSmall',
            parent=styles['Normal'],
            fontSize=9,
            leading=13,
        ),
    }


def generate_quotation_pdf(quotation) -> bytes:
    """Build a professional, printable PDF document for a Quotation instance."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f'Quotation {quotation.reference_number}',
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'QuotationTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=NAVY,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        'QuotationSubtitle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#5A6872'),
    )
    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading3'],
        fontSize=10,
        textColor=NAVY,
        spaceBefore=8,
        spaceAfter=4,
    )
    normal_small = ParagraphStyle(
        'NormalSmall',
        parent=styles['Normal'],
        fontSize=9,
        leading=13,
    )

    elements = []

    # Header banner
    header_data = [
        [
            Paragraph('<b>OFFICIAL QUOTATION</b>', title_style),
            Paragraph(
                f'<b>Ref:</b> {quotation.reference_number}<br/>'
                f'<b>RFQ Ref:</b> {quotation.rfq.reference_number}<br/>'
                f'<b>Date Issued:</b> {quotation.issued_at.strftime("%Y-%m-%d")}<br/>'
                f'<b>Valid Until:</b> {quotation.valid_until.strftime("%Y-%m-%d") if quotation.valid_until else "N/A"}<br/>'
                f'<b>Status:</b> {quotation.get_status_display()}',
                normal_small,
            ),
        ],
        [
            Paragraph('Digital Procurement Ecosystem — From Tender to Delivery. All in One.', subtitle_style),
            '',
        ],
    ]
    header_table = Table(header_data, colWidths=[108 * mm, 70 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LINEBELOW', (0, 1), (-1, 1), 1.5, NAVY),
                ('BOTTOMPADDING', (0, 1), (-1, 1), 8),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 10))

    # Supplier & Bidder party information
    supplier = quotation.supplier
    bidder = quotation.bidder
    bidder_profile = getattr(bidder, 'bidder_profile', None)
    bidder_org = bidder_profile.organization_name if bidder_profile and bidder_profile.organization_name else 'Individual / Organization'
    bidder_phone = bidder_profile.phone_number if bidder_profile else bidder.phone_number
    bidder_addr = bidder_profile.address if bidder_profile else ''

    party_data = [
        [
            Paragraph('<b>SUPPLIER INFORMATION</b>', section_heading),
            Paragraph('<b>PREPARED FOR (BIDDER)</b>', section_heading),
        ],
        [
            Paragraph(
                f'<b>{supplier.business_name}</b><br/>'
                f'Reg No: {supplier.registration_number or "N/A"}<br/>'
                f'Contact: {supplier.contact_person}<br/>'
                f'Email: {supplier.email}<br/>'
                f'Phone: {supplier.phone_number}<br/>'
                f'Location: {supplier.location}<br/>'
                f'Address: {supplier.address}',
                normal_small,
            ),
            Paragraph(
                f'<b>{bidder.full_name}</b><br/>'
                f'Organization: {bidder_org}<br/>'
                f'Email: {bidder.email}<br/>'
                f'Phone: {bidder_phone or "N/A"}<br/>'
                f'Address: {bidder_addr or "N/A"}<br/>'
                f'Delivery Location: {quotation.rfq.delivery_location}',
                normal_small,
            ),
        ],
    ]
    party_table = Table(party_data, colWidths=[89 * mm, 89 * mm])
    party_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), LIGHT_BG),
                ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('PADDING', (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(party_table)
    elements.append(Spacer(1, 12))

    # Items table
    elements.append(Paragraph('<b>QUOTED ITEMS</b>', section_heading))
    item_rows = [['#', 'Product / Description', 'Qty', 'Unit', f'Unit Price ({quotation.currency})', f'Line Total ({quotation.currency})']]
    for idx, item in enumerate(quotation.items.all(), start=1):
        desc = item.product_name
        if item.notes:
            desc = f'{desc}\n({item.notes})'
        item_rows.append(
            [
                str(idx),
                Paragraph(desc.replace('\n', '<br/>'), normal_small),
                str(item.quantity),
                item.unit_of_measurement,
                f'{item.unit_price:,.2f}',
                f'{item.line_total:,.2f}',
            ]
        )

    items_table = Table(item_rows, colWidths=[10 * mm, 76 * mm, 16 * mm, 22 * mm, 27 * mm, 27 * mm])
    items_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), NAVY),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('ALIGN', (2, 1), (2, -1), 'RIGHT'),
                ('ALIGN', (4, 0), (5, -1), 'RIGHT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('PADDING', (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 10))

    # Totals summary
    totals_data = [
        ['Subtotal', f'{quotation.currency} {quotation.subtotal:,.2f}'],
        ['Delivery Cost', f'{quotation.currency} {quotation.delivery_cost:,.2f}'],
        ['Applicable Taxes', f'{quotation.currency} {quotation.tax_amount:,.2f}'],
        ['TOTAL AMOUNT', f'{quotation.currency} {quotation.total_amount:,.2f}'],
    ]
    totals_table = Table(totals_data, colWidths=[45 * mm, 45 * mm], hAlign='RIGHT')
    totals_table.setStyle(
        TableStyle(
            [
                ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('BACKGROUND', (0, -1), (-1, -1), NAVY),
                ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
                ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('PADDING', (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(totals_table)
    elements.append(Spacer(1, 12))

    # Delivery estimate and terms
    elements.append(Paragraph('<b>DELIVERY & TERMS</b>', section_heading))
    elements.append(
        Paragraph(
            f'<b>Delivery Estimate:</b> {quotation.delivery_estimate}<br/>'
            f'<b>Validity Period:</b> {quotation.validity_days} days '
            f'(until {quotation.valid_until.strftime("%Y-%m-%d") if quotation.valid_until else "N/A"})<br/>'
            f'<b>Terms & Conditions:</b><br/>{(quotation.terms_and_conditions or "Standard supplier terms apply.").replace(chr(10), "<br/>")}',
            normal_small,
        )
    )

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


def generate_rfq_pdf(
    *,
    bidder,
    supplier_groups: list[dict],
    delivery_location: str,
    required_delivery_date,
    additional_instructions: str = '',
    reference_number: str = 'DRAFT PREVIEW',
    is_preview: bool = True,
) -> bytes:
    """Build a PDF document for a Bidder's Request for Quotation (preview or submitted)."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f'RFQ {reference_number}',
    )
    st = _get_pdf_styles()
    elements = []

    heading_text = 'REQUEST FOR QUOTATION (PREVIEW)' if is_preview else 'REQUEST FOR QUOTATION'
    status_label = 'DRAFT - NOT YET SENT' if is_preview else 'SUBMITTED'
    date_str = required_delivery_date.strftime('%Y-%m-%d') if hasattr(required_delivery_date, 'strftime') else str(required_delivery_date)

    header_data = [
        [
            Paragraph(f'<b>{escape(heading_text)}</b>', st['title']),
            Paragraph(
                f'<b>Ref:</b> {escape(reference_number)}<br/>'
                f'<b>Status:</b> {escape(status_label)}<br/>'
                f'<b>Required Delivery:</b> {escape(date_str)}',
                st['normal_small'],
            ),
        ],
        [
            Paragraph('Digital Procurement Ecosystem &mdash; From Tender to Delivery. All in One.', st['subtitle']),
            '',
        ],
    ]
    header_table = Table(header_data, colWidths=[112 * mm, 66 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LINEBELOW', (0, 1), (-1, 1), 1.5, NAVY),
                ('BOTTOMPADDING', (0, 1), (-1, 1), 8),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 10))

    bidder_profile = getattr(bidder, 'bidder_profile', None)
    bidder_org = bidder_profile.organization_name if bidder_profile and bidder_profile.organization_name else 'Individual / Organization'
    bidder_phone = bidder_profile.phone_number if bidder_profile else bidder.phone_number

    bidder_table = Table(
        [
            [Paragraph('<b>REQUESTED BY (BIDDER)</b>', st['section']), Paragraph('<b>DELIVERY DETAILS</b>', st['section'])],
            [
                Paragraph(
                    f'<b>{escape(bidder.full_name)}</b><br/>'
                    f'Organization: {escape(bidder_org)}<br/>'
                    f'Email: {escape(bidder.email)}<br/>'
                    f'Phone: {escape(bidder_phone or "N/A")}',
                    st['normal_small'],
                ),
                Paragraph(
                    f'<b>Delivery Location:</b> {escape(delivery_location)}<br/>'
                    f'<b>Required Delivery Date:</b> {escape(date_str)}<br/>'
                    f'<b>Instructions:</b> {escape(additional_instructions or "None")}',
                    st['normal_small'],
                ),
            ],
        ],
        colWidths=[89 * mm, 89 * mm],
    )
    bidder_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), LIGHT_BG),
                ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('PADDING', (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(bidder_table)
    elements.append(Spacer(1, 12))

    for group in supplier_groups:
        supplier = group['supplier']
        elements.append(
            Paragraph(
                f'<b>SUPPLIER: {escape(supplier.business_name)}</b> ({escape(supplier.location)})',
                st['section'],
            )
        )
        rows = [['#', 'Product / Service', 'Qty', 'Unit', 'Listed Price', 'Est. Subtotal', 'Specifications']]
        for idx, item in enumerate(group['items'], start=1):
            product = item['product']
            qty = int(item['quantity'])
            unit = item['unit_of_measurement']
            specs = item.get('additional_specifications') or '-'
            est_sub = product.price * qty
            rows.append(
                [
                    str(idx),
                    Paragraph(escape(product.name), st['normal_small']),
                    str(qty),
                    escape(unit),
                    f'{product.currency} {product.price:,.2f}',
                    f'{product.currency} {est_sub:,.2f}',
                    Paragraph(escape(specs), st['normal_small']),
                ]
            )
        tbl = Table(rows, colWidths=[8 * mm, 48 * mm, 14 * mm, 18 * mm, 26 * mm, 28 * mm, 36 * mm])
        tbl.setStyle(
            TableStyle(
                [
                    ('BACKGROUND', (0, 0), (-1, 0), NAVY),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 8),
                    ('ALIGN', (2, 1), (2, -1), 'RIGHT'),
                    ('ALIGN', (4, 0), (5, -1), 'RIGHT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                    ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                    ('INNERGRID', (0, 0), (-1, -1), 0.5, BORDER_GREY),
                    ('PADDING', (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(tbl)
        elements.append(Spacer(1, 10))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
