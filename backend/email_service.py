"""Order confirmation emails via Resend.

Sends two emails on payment capture:
  1. Customer — branded HTML order summary with PDF invoice attached.
  2. Admin — plain notification of the new sale.

All failures are logged and swallowed so email issues never break the order
flow. Non-blocking via asyncio.to_thread since the Resend SDK is synchronous.
"""
import asyncio
import base64
import io
import logging
import os
from datetime import datetime
from typing import Optional

import httpx
import resend
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
)

logger = logging.getLogger('email_service')

FROM_EMAIL = os.environ.get('RESEND_FROM_EMAIL', 'orders@ghp-health.com')
ADMIN_NOTIFY_EMAIL = os.environ.get('ADMIN_NOTIFY_EMAIL', 'GHP-Health@outlook.com')
BUSINESS_NAME = 'GHP-Health'
BUSINESS_TAGLINE = 'Research-grade peptides'
BUSINESS_URL = 'https://www.ghp-health.com'
LOGO_URL = 'https://customer-assets.emergentagent.com/job_ghp-ecommerce-pay/artifacts/0f0tlig3_ghp%20logo.jpg'

# In-memory cache of the logo bytes (fetched once per worker process).
_LOGO_BYTES: Optional[bytes] = None


def _load_logo_bytes() -> Optional[bytes]:
    global _LOGO_BYTES
    if _LOGO_BYTES is not None:
        return _LOGO_BYTES or None
    try:
        r = httpx.get(LOGO_URL, timeout=10.0)
        if r.status_code == 200 and r.content:
            _LOGO_BYTES = r.content
            return _LOGO_BYTES
    except Exception as e:  # pragma: no cover
        logger.warning(f'logo fetch failed: {e}')
    _LOGO_BYTES = b''  # sentinel so we don't retry every send
    return None


def _address_block(a: dict, include_email: bool = False, include_phone: bool = True) -> list[str]:
    """Return non-empty lines describing an address for use in either PDF or HTML."""
    if not a:
        return []
    lines = [f"{a.get('first_name', '')} {a.get('last_name', '')}".strip()]
    if include_email and a.get('email'):
        lines.append(a['email'])
    if include_phone and a.get('phone'):
        lines.append(a['phone'])
    lines.append(a.get('address1', ''))
    if a.get('address2'):
        lines.append(a['address2'])
    city_pc = ', '.join(x for x in [a.get('city', ''), a.get('postcode', '')] if x)
    if city_pc:
        lines.append(city_pc)
    if a.get('country'):
        lines.append(a['country'])
    return [ln for ln in lines if ln]


def _billing_differs(shipping: dict, billing: Optional[dict]) -> bool:
    if not billing:
        return False
    return (
        billing.get('address1') != shipping.get('address1')
        or billing.get('postcode') != shipping.get('postcode')
        or billing.get('city') != shipping.get('city')
        or billing.get('first_name') != shipping.get('first_name')
        or billing.get('last_name') != shipping.get('last_name')
    )


def _init_resend() -> bool:
    key = os.environ.get('RESEND_API_KEY', '').strip()
    if not key:
        return False
    resend.api_key = key
    return True


# ---------------- PDF INVOICE ----------------
def build_invoice_pdf(order: dict, settings: Optional[dict] = None) -> bytes:
    """Generate a simple branded PDF invoice from an order document."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"Invoice {order.get('order_number', '')}",
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle('h1', parent=styles['Heading1'], fontSize=22, textColor=colors.HexColor('#0284c7'))
    small = ParagraphStyle('small', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#64748b'))
    label = ParagraphStyle('label', parent=styles['Normal'], fontSize=8, textColor=colors.HexColor('#64748b'), spaceAfter=2)
    body = ParagraphStyle('body', parent=styles['Normal'], fontSize=10, leading=13)

    elems = []

    # Header — logo (if available) + brand text side by side
    logo_bytes = _load_logo_bytes()
    if logo_bytes:
        try:
            logo_img = Image(io.BytesIO(logo_bytes), width=22 * mm, height=22 * mm)
            brand_cell = [
                Paragraph(f"<b>{BUSINESS_NAME}</b>", h1),
                Paragraph(BUSINESS_TAGLINE, small),
                Paragraph(BUSINESS_URL, small),
            ]
            header_tbl = Table([[logo_img, brand_cell]], colWidths=[28 * mm, 145 * mm])
            header_tbl.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ]))
            elems.append(header_tbl)
        except Exception as e:
            logger.warning(f'logo embed failed: {e}')
            elems.append(Paragraph(f"<b>{BUSINESS_NAME}</b>", h1))
            elems.append(Paragraph(BUSINESS_TAGLINE, small))
            elems.append(Paragraph(BUSINESS_URL, small))
    else:
        elems.append(Paragraph(f"<b>{BUSINESS_NAME}</b>", h1))
        elems.append(Paragraph(BUSINESS_TAGLINE, small))
        elems.append(Paragraph(BUSINESS_URL, small))
    elems.append(Spacer(1, 8 * mm))

    # Invoice title + meta
    meta_data = [
        [Paragraph('<b>INVOICE</b>', ParagraphStyle('t', parent=styles['Heading2'], fontSize=16)),
         Paragraph(f"<b>Order #</b> {order.get('order_number', '')}", body)],
        ['', Paragraph(f"<b>Date</b> {datetime.utcnow().strftime('%d %b %Y')}", body)],
        ['', Paragraph(f"<b>Status</b> {order.get('payment_status', 'pending').upper()}", body)],
    ]
    meta_tbl = Table(meta_data, colWidths=[110 * mm, 65 * mm])
    meta_tbl.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    elems.append(meta_tbl)
    elems.append(Spacer(1, 6 * mm))

    # Bill to (uses billing_address if present, else shipping)
    addr = order.get('shipping_address', {}) or {}
    billing = order.get('billing_address') or None
    billing_differs = bool(billing) and (
        billing.get('address1') != addr.get('address1')
        or billing.get('postcode') != addr.get('postcode')
        or billing.get('city') != addr.get('city')
        or billing.get('first_name') != addr.get('first_name')
        or billing.get('last_name') != addr.get('last_name')
    )
    bill_source = billing if billing_differs else addr
    bill_to_lines = [
        f"{bill_source.get('first_name', '')} {bill_source.get('last_name', '')}".strip(),
        addr.get('email', ''),
        bill_source.get('phone', '') or addr.get('phone', ''),
        bill_source.get('address1', ''),
        bill_source.get('address2', ''),
        f"{bill_source.get('city', '')}, {bill_source.get('postcode', '')}",
        bill_source.get('country', ''),
    ]
    bill_to = '<br/>'.join(line for line in bill_to_lines if line)
    if billing_differs:
        ship_to_lines = [
            f"{addr.get('first_name', '')} {addr.get('last_name', '')}".strip(),
            addr.get('address1', ''),
            addr.get('address2', ''),
            f"{addr.get('city', '')}, {addr.get('postcode', '')}",
            addr.get('country', ''),
        ]
        ship_to = '<br/>'.join(line for line in ship_to_lines if line)
        addr_tbl = Table(
            [[Paragraph('BILL TO', label), Paragraph('SHIP TO', label)],
             [Paragraph(bill_to, body), Paragraph(ship_to, body)]],
            colWidths=[87 * mm, 88 * mm],
        )
        addr_tbl.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP')]))
        elems.append(addr_tbl)
    else:
        elems.append(Paragraph('BILL TO', label))
        elems.append(Paragraph(bill_to, body))
    elems.append(Spacer(1, 6 * mm))

    # Items table
    items = order.get('items', [])
    rows = [['Item', 'Option', 'Qty', 'Price', 'Line total']]
    for it in items:
        rows.append([
            Paragraph(str(it.get('name', '')), body),
            str(it.get('option') or '—'),
            str(int(it.get('qty', 0))),
            f"£{float(it.get('price', 0)):.2f}",
            f"£{float(it.get('price', 0)) * int(it.get('qty', 0)):.2f}",
        ])
    items_tbl = Table(rows, colWidths=[75 * mm, 25 * mm, 15 * mm, 25 * mm, 30 * mm])
    items_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#334155')),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elems.append(items_tbl)
    elems.append(Spacer(1, 6 * mm))

    # Totals
    sub = float(order.get('subtotal', 0))
    disc = float(order.get('discount', 0))
    ship = float(order.get('shipping', 0))
    total = float(order.get('total', 0))
    total_rows = [['Subtotal', f"£{sub:.2f}"]]
    if disc > 0:
        total_rows.append([f"Discount ({order.get('promo_code','')})", f"-£{disc:.2f}"])
    total_rows.append(['Shipping', 'FREE' if ship == 0 else f"£{ship:.2f}"])
    total_rows.append(['Total', f"£{total:.2f}"])
    tot_tbl = Table(total_rows, colWidths=[130 * mm, 40 * mm])
    tot_tbl.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, -1), (-1, -1), 12),
        ('TOPPADDING', (0, -1), (-1, -1), 6),
        ('LINEABOVE', (0, -1), (-1, -1), 0.75, colors.HexColor('#334155')),
    ]))
    elems.append(tot_tbl)
    elems.append(Spacer(1, 8 * mm))

    bank = settings or {}
    if order.get('payment_status') != 'paid' and not bank.get('bank_account_number'):
        elems.append(Paragraph('<b>HOW TO PAY</b>', body))
        elems.append(Spacer(1, 2 * mm))
        elems.append(Paragraph(f"Pay securely online by Visa, Mastercard, American Express, Apple Pay or Google Pay: "
                               f"<a href='{_site_base()}/pay/{order.get('id', '')}' color='#0284c7'>{_site_base()}/pay/{order.get('id', '')}</a>", body))
        elems.append(Spacer(1, 6 * mm))
    if order.get('payment_status') != 'paid' and bank.get('bank_account_number'):
        elems.append(Paragraph('<b>PAY BY BANK TRANSFER</b>', body))
        elems.append(Spacer(1, 2 * mm))
        bank_rows = [
            ['Account name', bank.get('bank_account_name', '')],
            ['Sort code', bank.get('bank_sort_code', '')],
            ['Account number', bank.get('bank_account_number', '')],
            ['Reference', order.get('order_number', '')],
            ['Amount', f"£{total:.2f}"],
        ]
        bank_tbl = Table(bank_rows, colWidths=[45 * mm, 125 * mm])
        bank_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
            ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#334155')),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#64748b')),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        elems.append(bank_tbl)
        elems.append(Spacer(1, 2 * mm))
        elems.append(Paragraph(
            f"Please use <b>{order.get('order_number', '')}</b> as the payment reference. "
            "Your order is dispatched once the transfer has been received.",
            small,
        ))
        elems.append(Spacer(1, 8 * mm))

    # Footer
    elems.append(Paragraph(
        f"Thank you for your order. If you have any questions, reply to this email or contact us at {BUSINESS_URL}.",
        small,
    ))
    elems.append(Spacer(1, 3 * mm))
    elems.append(Paragraph(
        f"{BUSINESS_NAME} — {BUSINESS_TAGLINE}. Products are supplied strictly for laboratory research use only.",
        small,
    ))

    doc.build(elems)
    return buf.getvalue()


# ---------------- HTML EMAIL ----------------
def _addresses_html(order: dict) -> str:
    """Ship-to + bill-to blocks for HTML emails. Two columns when addresses
    differ, one column when they don't."""
    ship = order.get('shipping_address') or {}
    bill = order.get('billing_address') or None
    differs = _billing_differs(ship, bill)

    def block_html(title: str, lines: list[str]) -> str:
        inner = '<br/>'.join(lines) if lines else '&mdash;'
        return (
            '<td valign="top" style="padding:0 12px 0 0;">'
            f'<div style="font-size:10px;letter-spacing:1px;font-weight:700;color:#94a3b8;text-transform:uppercase;margin-bottom:6px;">{title}</div>'
            f'<div style="font-size:13px;color:#334155;line-height:1.5;">{inner}</div>'
            '</td>'
        )

    if differs:
        cells = (
            block_html('Bill to', _address_block(bill, include_phone=True))
            + block_html('Ship to', _address_block(ship, include_phone=True))
        )
    else:
        cells = block_html('Ship to / Bill to', _address_block(ship, include_email=True, include_phone=True))
    return (
        f'<table role="presentation" width="100%" style="border-collapse:collapse;margin:16px 0 24px 0;">'
        f'<tr>{cells}</tr>'
        f'</table>'
    )


def _whatsapp_invite_html(settings: Optional[dict]) -> str:
    """Return a green CTA block for the customer email if an invite URL is
    configured — otherwise an empty string. Kept isolated so the surrounding
    email HTML doesn't have to care whether the setting is populated."""
    s = settings or {}
    url = (s.get('whatsapp_invite_url') or '').strip()
    if not url:
        return ''
    headline = s.get('whatsapp_invite_headline') or 'Join our WhatsApp community'
    body = s.get('whatsapp_invite_body') or 'Get first-look drops, batch updates, restock alerts and peer discussion.'
    return f"""
<div style="margin-top:24px;padding:20px;background:#e8f7ee;border:1px solid #b7e4c4;border-radius:8px;">
  <table role="presentation" width="100%" style="border-collapse:collapse;">
    <tr>
      <td valign="middle" style="width:44px;">
        <div style="width:36px;height:36px;background:#25D366;border-radius:50%;text-align:center;line-height:36px;color:#ffffff;font-weight:800;font-size:16px;">W</div>
      </td>
      <td valign="middle" style="padding-left:12px;">
        <div style="font-size:14px;font-weight:800;color:#065f46;">{headline}</div>
        <div style="font-size:12px;color:#047857;line-height:1.5;margin-top:2px;">{body}</div>
      </td>
    </tr>
    <tr>
      <td colspan="2" style="padding-top:14px;">
        <a href="{url}" style="display:inline-block;background:#25D366;color:#ffffff;font-weight:800;text-transform:uppercase;letter-spacing:0.6px;font-size:13px;padding:11px 22px;border-radius:6px;text-decoration:none;">Join the group →</a>
      </td>
    </tr>
  </table>
</div>
""".strip()


def _order_summary_html(order: dict, settings: Optional[dict] = None, heading: str = 'Thank you for your order!',
                        intro: str = "We've received your payment and are preparing your order.", extra_html: str = '') -> str:
    items_html = ''
    for it in order.get('items', []):
        opt = f" ({it['option']})" if it.get('option') else ''
        line = float(it.get('price', 0)) * int(it.get('qty', 0))
        items_html += (
            '<tr>'
            f'<td style="padding:8px 4px;border-bottom:1px solid #e2e8f0;">{int(it.get("qty", 0))}× {it.get("name", "")}{opt}</td>'
            f'<td align="right" style="padding:8px 4px;border-bottom:1px solid #e2e8f0;font-variant-numeric:tabular-nums;">£{line:.2f}</td>'
            '</tr>'
        )

    disc = float(order.get('discount', 0))
    disc_row = ''
    if disc > 0:
        disc_row = (
            '<tr>'
            f'<td style="padding:4px;color:#065f46;">Discount ({order.get("promo_code","")})</td>'
            f'<td align="right" style="padding:4px;color:#065f46;">-£{disc:.2f}</td>'
            '</tr>'
        )
    ship = float(order.get('shipping', 0))
    ship_str = 'FREE' if ship == 0 else f'£{ship:.2f}'
    addresses_html = _addresses_html(order)
    return f"""
<table role="presentation" width="100%" style="border-collapse:collapse;background:#f8fafc;padding:24px 0;">
  <tr><td align="center">
    <table role="presentation" width="600" style="border-collapse:collapse;background:#ffffff;border-radius:8px;overflow:hidden;font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;">
      <tr>
        <td style="padding:24px 32px;background:#0f172a;color:#ffffff;">
          <table role="presentation" width="100%" style="border-collapse:collapse;">
            <tr>
              <td valign="middle" style="width:56px;">
                <img src="{LOGO_URL}" alt="{BUSINESS_NAME}" width="48" height="48" style="display:block;border-radius:6px;" />
              </td>
              <td valign="middle" style="padding-left:14px;">
                <div style="font-size:20px;font-weight:800;letter-spacing:0.5px;">{BUSINESS_NAME}</div>
                <div style="font-size:12px;color:#94a3b8;">{BUSINESS_TAGLINE}</div>
              </td>
            </tr>
          </table>
        </td>
      </tr>
      <tr>
        <td style="padding:32px;">
          <h1 style="margin:0 0 8px 0;font-size:22px;color:#0f172a;">{heading}</h1>
          <p style="margin:0 0 16px 0;color:#475569;font-size:14px;">
            {intro}
          </p>
          <p style="margin:0 0 8px 0;font-size:13px;color:#334155;">
            Order number: <strong style="font-family:'Courier New',monospace;color:#0284c7;">{order.get('order_number','')}</strong>
          </p>
          {extra_html}
          {addresses_html}
          <table role="presentation" width="100%" style="border-collapse:collapse;font-size:14px;color:#334155;">
            {items_html}
            <tr><td style="padding:8px 4px;">Subtotal</td>
                <td align="right" style="padding:8px 4px;">£{float(order.get('subtotal',0)):.2f}</td></tr>
            {disc_row}
            <tr><td style="padding:4px;">Shipping</td><td align="right" style="padding:4px;">{ship_str}</td></tr>
            <tr>
              <td style="padding:12px 4px;border-top:2px solid #0f172a;font-weight:700;font-size:16px;">Total</td>
              <td align="right" style="padding:12px 4px;border-top:2px solid #0f172a;font-weight:700;font-size:16px;">£{float(order.get('total',0)):.2f}</td>
            </tr>
          </table>
          <p style="margin:24px 0 0 0;color:#475569;font-size:13px;line-height:1.5;">
            A PDF invoice is attached to this email for your records.
          </p>

          <div style="margin-top:32px;padding:20px 20px 16px 20px;background:#f8fafc;border-radius:8px;border:1px solid #e2e8f0;">
            <div style="font-size:11px;letter-spacing:1.5px;font-weight:700;color:#0284c7;text-transform:uppercase;margin-bottom:14px;">What happens next?</div>
            <table role="presentation" width="100%" style="border-collapse:collapse;">
              <tr>
                <td valign="top" style="width:32px;padding-bottom:12px;">
                  <div style="width:26px;height:26px;border-radius:50%;background:#0f172a;color:#ffffff;font-weight:700;font-size:12px;text-align:center;line-height:26px;">1</div>
                </td>
                <td valign="top" style="padding-bottom:12px;padding-left:8px;">
                  <div style="font-size:13px;font-weight:700;color:#0f172a;">Order confirmed</div>
                  <div style="font-size:12px;color:#64748b;line-height:1.5;">We're preparing your parcel today.</div>
                </td>
              </tr>
              <tr>
                <td valign="top" style="padding-bottom:12px;">
                  <div style="width:26px;height:26px;border-radius:50%;background:#0f172a;color:#ffffff;font-weight:700;font-size:12px;text-align:center;line-height:26px;">2</div>
                </td>
                <td valign="top" style="padding-bottom:12px;padding-left:8px;">
                  <div style="font-size:13px;font-weight:700;color:#0f172a;">Dispatched within 24 hours</div>
                  <div style="font-size:12px;color:#64748b;line-height:1.5;">You'll receive a tracking email as soon as your parcel is on its way.</div>
                </td>
              </tr>
              <tr>
                <td valign="top">
                  <div style="width:26px;height:26px;border-radius:50%;background:#0f172a;color:#ffffff;font-weight:700;font-size:12px;text-align:center;line-height:26px;">3</div>
                </td>
                <td valign="top" style="padding-left:8px;">
                  <div style="font-size:13px;font-weight:700;color:#0f172a;">Delivery in 1&ndash;3 working days</div>
                  <div style="font-size:12px;color:#64748b;line-height:1.5;">Royal Mail Tracked delivery to your shipping address.</div>
                </td>
              </tr>
            </table>
          </div>

          <p style="margin:20px 0 0 0;color:#64748b;font-size:12px;line-height:1.5;">
            Any questions? Just reply to this email or write to
            <a href="mailto:{ADMIN_NOTIFY_EMAIL}" style="color:#0284c7;">{ADMIN_NOTIFY_EMAIL}</a>.
          </p>

          {_whatsapp_invite_html(settings)}
        </td>
      </tr>
      <tr>
        <td style="padding:16px 32px 24px 32px;background:#f1f5f9;color:#64748b;font-size:11px;">
          {BUSINESS_NAME} · Products supplied strictly for laboratory research use only.<br/>
          <a href="{BUSINESS_URL}" style="color:#0284c7;">{BUSINESS_URL}</a>
        </td>
      </tr>
    </table>
  </td></tr>
</table>
""".strip()


def _admin_notify_html(order: dict) -> str:
    ship = order.get('shipping_address', {}) or {}
    cust = f"{ship.get('first_name','')} {ship.get('last_name','')}".strip() or '—'
    items_str = ', '.join(
        f"{int(i.get('qty',0))}× {i.get('name','')}" for i in order.get('items', [])
    )
    addresses_html = _addresses_html(order)
    return f"""
<div style="font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;padding:16px;max-width:640px;">
  <table role="presentation" width="100%" style="border-collapse:collapse;margin-bottom:16px;">
    <tr>
      <td valign="middle" style="width:56px;">
        <img src="{LOGO_URL}" alt="{BUSINESS_NAME}" width="44" height="44" style="display:block;border-radius:6px;" />
      </td>
      <td valign="middle" style="padding-left:12px;">
        <h2 style="margin:0;color:#0f172a;font-size:18px;">New order — {order.get('order_number','')}</h2>
        <p style="margin:2px 0 0 0;font-size:12px;color:#64748b;">{BUSINESS_NAME}</p>
      </td>
    </tr>
  </table>
  <p style="margin:4px 0;"><strong>Customer:</strong> {cust} &lt;{ship.get('email','—')}&gt;</p>
  <p style="margin:4px 0;"><strong>Items:</strong> {items_str}</p>
  <p style="margin:4px 0;"><strong>Total:</strong> £{float(order.get('total',0)):.2f} ({order.get('payment_status','')})</p>
  <p style="margin:4px 0;"><strong>Source:</strong> {order.get('source') or 'web'}</p>
  {addresses_html}
  <p><a href="{BUSINESS_URL}/admin/orders/{order.get('id','')}" style="color:#0284c7;">Open in admin dashboard</a></p>
</div>
""".strip()


# ---------------- SEND ----------------
async def send_order_emails(order: dict) -> None:
    """Fire the customer confirmation + admin notification for a paid order.
    Never raises — logs failures instead."""
    if not _init_resend():
        logger.warning('RESEND_API_KEY not set — skipping order emails')
        return

    order_number = order.get('order_number', '?')

    # Fetch settings once for any dynamic content in the customer email
    # (currently: the WhatsApp community invite CTA). Non-fatal if the
    # settings collection is empty — we just skip the extra block.
    try:
        from db import db as _db
        settings_doc = await _db.settings.find_one({'_singleton': True}) or {}
    except Exception as e:
        logger.warning(f'settings lookup failed for email: {e}')
        settings_doc = {}

    # Build the PDF once — used for both customer and admin emails.
    try:
        pdf_bytes = await asyncio.to_thread(build_invoice_pdf, order)
    except Exception as e:
        logger.warning(f'invoice PDF build failed for {order_number}: {e}')
        pdf_bytes = None

    customer_email = (order.get('shipping_address') or {}).get('email', '')
    # Skip the placeholder we use before the customer fills their address
    if customer_email and customer_email != 'pending@ghp-health.com':
        try:
            params = {
                'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>',
                'to': [customer_email],
                'subject': f'Order confirmed — {order_number}',
                'html': _order_summary_html(order, settings_doc),
            }
            if pdf_bytes:
                params['attachments'] = [{
                    'filename': f'Invoice-{order_number}.pdf',
                    'content': list(pdf_bytes),
                }]
            res = await asyncio.to_thread(resend.Emails.send, params)
            logger.info(f'customer email sent for {order_number}: {res.get("id")}')
        except Exception as e:
            logger.error(f'customer email failed for {order_number}: {e}')
    else:
        logger.info(f'skipping customer email for {order_number} — placeholder address')

    if ADMIN_NOTIFY_EMAIL:
        try:
            params = {
                'from': f'{BUSINESS_NAME} orders <{FROM_EMAIL}>',
                'to': [ADMIN_NOTIFY_EMAIL],
                'subject': f'New order {order_number} — £{float(order.get("total", 0)):.2f}',
                'html': _admin_notify_html(order),
            }
            if pdf_bytes:
                params['attachments'] = [{
                    'filename': f'Invoice-{order_number}.pdf',
                    'content': list(pdf_bytes),
                }]
            res = await asyncio.to_thread(resend.Emails.send, params)
            logger.info(f'admin notify sent for {order_number}: {res.get("id")}')
        except Exception as e:
            logger.error(f'admin notify failed for {order_number}: {e}')


def _bank_details_html(order: dict, settings: dict) -> str:
    def row(label, value):
        return (f'<tr><td style="padding:6px 0;color:#64748b;font-size:13px;width:140px;">{label}</td>'
                f'<td style="padding:6px 0;font-weight:700;font-size:14px;font-family:\'Courier New\',monospace;">{value}</td></tr>')
    return f"""
          <div style="margin:0 0 20px 0;padding:16px 20px;background:#f0f9ff;border:1px solid #bae6fd;border-radius:8px;">
            <p style="margin:0 0 4px 0;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:700;color:#0284c7;">Pay by bank transfer</p>
            <table role="presentation" style="border-collapse:collapse;">
              {row('Account name', settings.get('bank_account_name', ''))}
              {row('Sort code', settings.get('bank_sort_code', ''))}
              {row('Account number', settings.get('bank_account_number', ''))}
              {row('Reference', order.get('order_number', ''))}
              {row('Amount', f"£{float(order.get('total', 0)):.2f}")}
            </table>
            <p style="margin:10px 0 0 0;font-size:12px;color:#475569;line-height:1.5;">
              Please use your order number as the payment reference so we can match it quickly. We'll confirm by email as soon as the transfer arrives and your order will then be dispatched.
            </p>
          </div>
    """


async def send_invoice_email(order: dict, settings: Optional[dict] = None, note: str = '') -> dict:
    """Re-send the invoice to the customer. Unpaid + bank details configured →
    'new payment option' framing with transfer details; otherwise a plain copy.
    `note` (optional) is shown as a highlighted personal message at the top."""
    if not _init_resend():
        raise RuntimeError('Email is not configured (RESEND_API_KEY missing)')
    settings = settings or {}
    order_number = order.get('order_number', '?')
    customer_email = (order.get('shipping_address') or {}).get('email', '')
    if not customer_email or customer_email == 'pending@ghp-health.com':
        raise ValueError('This order has no customer email address')

    unpaid = order.get('payment_status') != 'paid'
    bank_ready = bool(settings.get('bank_account_number'))
    if unpaid and bank_ready:
        mode = 'bank_transfer'
        subject = f'New payment option for your order {order_number} — pay by bank transfer'
        heading = 'New payment option: pay by bank transfer'
        intro = (f'Your order <strong>{order_number}</strong> is still awaiting payment. You can now settle it by bank transfer '
                 'using the details below — the same details are on the attached invoice.')
        extra = _bank_details_html(order, settings)
    elif unpaid:
        mode = 'unpaid'
        subject = f'Complete your order {order_number} — pay securely by card'
        heading = 'Your order is waiting for payment'
        intro = (f'Your order <strong>{order_number}</strong> is reserved but still awaiting payment. '
                 'You can complete it in under a minute with Visa, Mastercard, American Express, Apple Pay or Google Pay — '
                 'card details are entered on our payment partner\'s secure 3-D Secure page and are never stored by us.')
        pay_url = f"{_site_base()}/pay/{order.get('id')}"
        extra = (f'<p style="text-align:center;margin:8px 0 22px"><a href="{pay_url}" style="display:inline-block;background:#0f172a;color:#fff;text-decoration:none;font-weight:700;padding:14px 30px;border-radius:6px;letter-spacing:1px;text-transform:uppercase;font-size:13px">Pay £{float(order.get("total") or 0):.2f} now</a></p>'
                 f'<p style="font-size:12px;color:#64748b;text-align:center;margin:0 0 18px">Or copy this link into your browser: <a href="{pay_url}" style="color:#0284c7;word-break:break-all">{pay_url}</a></p>')
    else:
        mode = 'paid'
        subject = f'Your invoice for order {order_number}'
        heading = 'Your invoice'
        intro = f'Here is a copy of the paid invoice for order <strong>{order_number}</strong>, for your records.'
        extra = ''

    pdf_bytes = await asyncio.to_thread(build_invoice_pdf, order, settings)
    note = (note or '').strip()
    if note:
        first = (order.get('shipping_address') or {}).get('first_name') or 'there'
        extra = (f'<div style="margin:0 0 20px 0;padding:14px 18px;background:#fffbeb;border:1px solid #fde68a;border-radius:8px;font-size:14px;line-height:1.6;color:#78350f">'
                 f'<strong>Hi {first},</strong><br/>{note}</div>') + extra
        subject = f'Our apologies — {subject[0].lower()}{subject[1:]}'
    params = {
        'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>',
        'to': [customer_email],
        'subject': subject,
        'html': _order_summary_html(order, settings, heading=heading, intro=intro, extra_html=extra),
        'attachments': [{'filename': f'Invoice-{order_number}.pdf', 'content': list(pdf_bytes)}],
    }
    res = await asyncio.to_thread(resend.Emails.send, params)
    logger.info(f'invoice re-sent for {order_number} ({mode}): {res.get("id")}')
    return {'sent_to': customer_email, 'mode': mode}


AREA_LABELS = {
    'weightloss': 'Weight loss',
    'peptide_info': 'Peptide information',
    'dosage_guide': 'Dosage guide',
    'how_to_guide': 'How-to guide (vials / pens)',
}


async def send_coaching_request_email(req: dict) -> None:
    """Notify the coach that a new coaching intake was received."""
    if not _init_resend():
        logger.warning('coaching notify skipped: RESEND_API_KEY not set')
        return

    coach_email = os.environ.get('COACH_EMAIL', 'coachghp@gmail.com').strip()
    area = AREA_LABELS.get(req.get('area', ''), req.get('area', 'Unknown'))
    name = f"{req.get('first_name', '')} {req.get('last_name', '')}".strip() or req.get('email', '')
    ref = req.get('id', '')[:8]

    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #0284c7;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#0284c7;font-weight:700;text-transform:uppercase;margin:0">GHP-Health · New coaching request</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">You have a new intake from {name}</h1>
      </div>
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px">
        <tr><td style="padding:6px 0;color:#64748b;width:110px">Name</td><td><strong>{name}</strong></td></tr>
        <tr><td style="padding:6px 0;color:#64748b">Email</td><td><a href="mailto:{req.get('email','')}">{req.get('email','')}</a></td></tr>
        <tr><td style="padding:6px 0;color:#64748b">Phone</td><td>{req.get('phone') or '—'}</td></tr>
        <tr><td style="padding:6px 0;color:#64748b">Area</td><td><strong>{area}</strong></td></tr>
      </table>
      {f'<div style="margin-top:16px;padding:12px;background:#f8fafc;border-radius:8px;font-size:14px;line-height:1.55"><p style="margin:0 0 6px;color:#64748b;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:700">Their message</p>{req.get("message","").replace(chr(10),"<br>")}</div>' if req.get('message') else ''}
      <div style="margin-top:20px;padding:12px;background:#ecfdf5;border-left:4px solid #10b981;border-radius:4px;font-size:12px">
        Waiver accepted at submission — peer-education only, not medical advice.
      </div>
      <p style="margin-top:24px;font-size:12px;color:#64748b">Log in at <a href="https://www.ghp-health.com/admin/coaching">the admin dashboard</a> to accept, decline, or reply.</p>
      <p style="font-size:11px;color:#94a3b8;margin-top:12px">Reference: {ref}</p>
    </div>
    """

    try:
        params = {
            'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>',
            'to': [coach_email],
            'reply_to': [req.get('email', FROM_EMAIL)],
            'subject': f'New coaching request · {area} · {name}',
            'html': html,
        }
        res = await asyncio.to_thread(resend.Emails.send, params)
        logger.info(f'coaching notify sent to {coach_email}: {res.get("id")}')
    except Exception as e:
        logger.error(f'coaching notify failed: {e}')


# --------------------------------------------------------- BLOCKED ATTEMPT

def _site_base() -> str:
    return os.environ.get('SITE_BASE_URL', '').rstrip('/') or BUSINESS_URL


async def send_membership_paylink_email(client: dict, order: dict, plan: dict, renewal: bool) -> None:
    """Customer: pay link for this month's coaching membership (first month or renewal)."""
    if not _init_resend():
        logger.warning('membership email skipped: RESEND_API_KEY not set')
        return
    to = (client.get('customer_email') or '').strip()
    if not to:
        return
    first = (client.get('customer_name') or '').split(' ')[0] or 'there'
    link = f"{_site_base()}/paylink/{order['id']}"
    amount = f"£{float(order.get('total') or 0):.2f}"
    plan_name = plan.get('name', 'Coaching')
    headline = f'Your {plan_name} coaching renewal is due' if renewal else f'Activate your {plan_name} coaching plan'
    body = (f'Your current month of {plan_name} coaching is coming to an end. Pay this month\'s membership to keep your '
            f'portal, plan and coach access running without a break.' if renewal else
            f'Your coach has set up your {plan_name} plan. Pay the first month below and your coaching portal unlocks straight away.')
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #c8a24a;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#b08a2e;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Coaching</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">{headline}</h1>
      </div>
      <p style="font-size:15px;line-height:1.6">Hi {first},</p>
      <p style="font-size:15px;line-height:1.6">{body}</p>
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px;margin:16px 0;background:#f8fafc;border-radius:8px">
        <tr><td style="padding:10px 14px;color:#64748b;width:120px">Plan</td><td style="padding:10px 14px"><strong>{plan_name}</strong> · monthly</td></tr>
        <tr><td style="padding:10px 14px;color:#64748b">Amount</td><td style="padding:10px 14px"><strong>{amount}</strong></td></tr>
        <tr><td style="padding:10px 14px;color:#64748b">Reference</td><td style="padding:10px 14px">{order.get('order_number', '')}</td></tr>
      </table>
      <p style="text-align:center;margin:24px 0">
        <a href="{link}" style="display:inline-block;background:#0f172a;color:#fff;text-decoration:none;font-weight:800;letter-spacing:1px;text-transform:uppercase;padding:14px 28px;border-radius:6px">Pay {amount} now</a>
      </p>
      <p style="font-size:12px;color:#64748b;line-height:1.6">Pay securely by card, Apple Pay or Google Pay. No card is stored and nothing is taken automatically — you pay each month using the link we send. Once paid, open your portal at <a href="{_site_base()}/portal">{_site_base().replace('https://', '')}/portal</a>.</p>
      <p style="font-size:11px;color:#94a3b8;margin-top:20px">Coaching is peer-to-peer education based on personal experience, not medical advice.</p>
    </div>
    """
    try:
        res = await asyncio.to_thread(resend.Emails.send, {
            'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>',
            'to': [to],
            'subject': f'{headline} · {amount}',
            'html': html,
        })
        logger.info(f'membership paylink email sent to {to}: {res.get("id")}')
    except Exception as e:
        logger.error(f'membership paylink email failed: {e}')


async def send_membership_lapsed_email(client: dict, order: Optional[dict]) -> None:
    if not _init_resend():
        return
    to = (client.get('customer_email') or '').strip()
    if not to:
        return
    first = (client.get('customer_name') or '').split(' ')[0] or 'there'
    link = f"{_site_base()}/paylink/{order['id']}" if order else f"{_site_base()}/account"
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <h1 style="font-size:20px;font-weight:900">Your coaching portal is paused</h1>
      <p style="font-size:15px;line-height:1.6">Hi {first}, this month's coaching membership hasn't been paid yet, so your portal is paused. Your plan, calendar and messages are all kept safe — pay below and access returns immediately.</p>
      <p style="text-align:center;margin:24px 0"><a href="{link}" style="display:inline-block;background:#0f172a;color:#fff;text-decoration:none;font-weight:800;letter-spacing:1px;text-transform:uppercase;padding:14px 28px;border-radius:6px">Reactivate my coaching</a></p>
      <p style="font-size:12px;color:#64748b">If you'd like to pause or stop coaching, just reply to this email and let your coach know.</p>
    </div>
    """
    try:
        await asyncio.to_thread(resend.Emails.send, {
            'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>', 'to': [to],
            'subject': 'Your coaching portal is paused — reactivate in one click', 'html': html,
        })
    except Exception as e:
        logger.error(f'membership lapsed email failed: {e}')


async def send_checkin_nudge_email(client: dict) -> None:
    if not _init_resend():
        return
    to = (client.get('customer_email') or '').strip()
    if not to:
        return
    first = (client.get('customer_name') or '').split(' ')[0] or 'there'
    link = f"{_site_base()}/portal/check-in"
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #c8a24a;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#b08a2e;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Coaching</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">Your weekly check-in is waiting</h1>
      </div>
      <p style="font-size:15px;line-height:1.6">Hi {first},</p>
      <p style="font-size:15px;line-height:1.6">We haven't had this week's check-in yet. It takes two minutes — weight (optional), how your energy, sleep and training felt, and anything you want your coach to know. Your coach reviews every check-in personally.</p>
      <p style="text-align:center;margin:24px 0"><a href="{link}" style="display:inline-block;background:#0f172a;color:#fff;text-decoration:none;font-weight:800;letter-spacing:1px;text-transform:uppercase;padding:14px 28px;border-radius:6px">Do my check-in</a></p>
      <p style="font-size:12px;color:#64748b">Already done it? Ignore this — it'll show as reviewed in your portal shortly.</p>
    </div>
    """
    res = await asyncio.to_thread(resend.Emails.send, {
        'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>', 'to': [to],
        'subject': 'Your weekly check-in is waiting', 'html': html,
    })
    logger.info(f'checkin nudge sent to {to}: {res.get("id")}')


async def send_certificate_email(client: dict, cert: dict, pdf_bytes: bytes, coach_note: str, coach_name: str) -> None:
    if not _init_resend():
        raise RuntimeError('RESEND_API_KEY not set')
    to = (client.get('customer_email') or '').strip()
    first = (client.get('customer_name') or '').split(' ')[0] or 'there'
    plan = cert.get('plan_name') or 'coaching'
    note_html = f'<div style="margin:18px 0;padding:14px 16px;background:#fdf6e3;border-left:4px solid #c8a24a;border-radius:6px;font-size:14px;line-height:1.6;color:#334155"><strong>A note from {coach_name}:</strong><br/>{coach_note}</div>' if coach_note else ''
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #c8a24a;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#b08a2e;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Coaching</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">Congratulations, {first} — your certificate is attached</h1>
      </div>
      <p style="font-size:15px;line-height:1.6">You've completed your {plan} plan. Your certificate is attached as a PDF, and a square share image is in your portal if you'd like to post it in the group.</p>
      {note_html}
      <p style="text-align:center;margin:24px 0"><a href="{_site_base()}/portal" style="display:inline-block;background:#0f172a;color:#fff;text-decoration:none;font-weight:800;letter-spacing:1px;text-transform:uppercase;padding:14px 28px;border-radius:6px">Open my portal</a></p>
      <p style="font-size:11px;color:#94a3b8;margin-top:20px">Coaching is peer-to-peer education based on personal experience, not medical advice.</p>
    </div>
    """
    res = await asyncio.to_thread(resend.Emails.send, {
        'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>', 'to': [to],
        'subject': f'Your {plan} completion certificate', 'html': html,
        'attachments': [{'filename': f'{BUSINESS_NAME}-certificate.pdf', 'content': list(pdf_bytes)}],
    })
    logger.info(f'certificate email sent to {to}: {res.get("id")}')


def _coaching_shell(title: str, body_html: str) -> str:
    return f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #c8a24a;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#b08a2e;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Coaching</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">{title}</h1>
      </div>
      {body_html}
      <p style="font-size:11px;color:#94a3b8;margin-top:20px">Coaching is peer-to-peer education based on personal experience, not medical advice.</p>
    </div>
    """


async def send_feedback_request_email(client: dict, note: str, coach_name: str) -> None:
    if not _init_resend():
        return
    to = (client.get('customer_email') or '').strip()
    if not to:
        return
    first = (client.get('customer_name') or '').split(' ')[0] or 'there'
    link = f"{_site_base()}/portal/feedback"
    note_html = f'<div style="margin:18px 0;padding:14px 16px;background:#fdf6e3;border-left:4px solid #c8a24a;border-radius:6px;font-size:14px;line-height:1.6;color:#334155"><strong>From {coach_name}:</strong><br/>{note}</div>' if note else ''
    body = f"""
      <p style="font-size:15px;line-height:1.6">Hi {first},</p>
      <p style="font-size:15px;line-height:1.6">You're at the end of your coaching plan — congratulations. Before your certificate is issued, {coach_name} would love two minutes of honest feedback: how it went, what could be better, and (optionally) a short quote for your certificate.</p>
      {note_html}
      <p style="text-align:center;margin:24px 0"><a href="{link}" style="display:inline-block;background:#0f172a;color:#fff;text-decoration:none;font-weight:800;letter-spacing:1px;text-transform:uppercase;padding:14px 28px;border-radius:6px">Leave my feedback</a></p>
    """
    res = await asyncio.to_thread(resend.Emails.send, {
        'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>', 'to': [to],
        'subject': 'Two minutes of feedback before your certificate', 'html': _coaching_shell('How did your coaching plan go?', body),
    })
    logger.info(f'feedback request sent to {to}: {res.get("id")}')


async def send_feedback_received_email(client: dict, fb: dict, coach_email: Optional[str]) -> None:
    """Owner + coach: a client has left feedback."""
    if not _init_resend():
        return
    recipients = [e for e in {ADMIN_NOTIFY_EMAIL, (coach_email or '').strip()} if e]
    if not recipients:
        return
    stars = lambda n: ('★' * int(n) + '☆' * (5 - int(n))) if n else '—'  # noqa: E731
    kind = 'End-of-plan feedback' if fb.get('kind') == 'end_of_plan' else 'Feedback'
    rows = [('Overall', stars(fb.get('rating_overall'))), ('Communication', stars(fb.get('rating_communication'))),
            ('Plan clarity', stars(fb.get('rating_clarity'))), ('Value for money', stars(fb.get('rating_value'))),
            ('Would recommend', f"{fb.get('nps')}/10" if fb.get('nps') is not None else '—'),
            ('Goal achieved', (fb.get('goal_achieved') or '—').capitalize())]
    table = ''.join(f'<tr><td style="padding:6px 0;color:#64748b;width:140px">{k}</td><td><strong>{v}</strong></td></tr>' for k, v in rows)
    block = lambda t, v: f'<div style="margin-top:14px"><p style="margin:0 0 4px;color:#64748b;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:700">{t}</p><p style="margin:0;font-size:14px;line-height:1.55">{v}</p></div>' if v else ''  # noqa: E731
    perms = ', '.join(p for p, ok in (('certificate', fb.get('allow_certificate')), ('public coaching page', fb.get('allow_public'))) if ok) or 'private only'
    body = f"""
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px">{table}</table>
      {block('What went well', fb.get('went_well'))}
      {block('What could be better', fb.get('improve'))}
      {block(f'Testimonial (may be used on: {perms})', fb.get('testimonial'))}
      <p style="margin-top:24px;font-size:12px;color:#64748b">Review it in the <a href="{_site_base()}/admin/coaching-kpis">owner KPIs</a> or the coach's client page.</p>
    """
    res = await asyncio.to_thread(resend.Emails.send, {
        'from': f'{BUSINESS_NAME} coaching <{FROM_EMAIL}>', 'to': recipients,
        'subject': f"{kind} from {client.get('customer_name') or 'a client'} · {fb.get('rating_overall')}/5",
        'html': _coaching_shell(f"{kind} from {client.get('customer_name') or 'a client'}", body),
    })
    logger.info(f'feedback received notice sent to {recipients}: {res.get("id")}')


async def send_blocked_attempt_email(entry: dict, addr: dict, channel: str, hits: int) -> None:
    """Alert the admin that a blocklisted customer tried to order again."""
    if not _init_resend() or not ADMIN_NOTIFY_EMAIL:
        logger.warning('blocked-attempt alert skipped: Resend not configured')
        return

    used_name = f"{addr.get('first_name', '')} {addr.get('last_name', '')}".strip() or '—'
    block_name = f"{entry.get('first_name', '')} {entry.get('last_name', '')}".strip() or '—'
    block_addr = ' · '.join(x for x in (entry.get('address1'), entry.get('postcode')) if x) or '—'
    used_addr = ', '.join(x for x in (addr.get('address1'), addr.get('address2'), addr.get('city'), addr.get('postcode'), addr.get('country')) if x) or '—'
    channel_label = 'Pay link' if channel == 'paylink' else 'Website checkout'

    def row(label, value):
        return f'<tr><td style="padding:6px 0;color:#64748b;width:130px;vertical-align:top">{label}</td><td><strong>{value}</strong></td></tr>'

    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #dc2626;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#dc2626;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Blocked order attempt</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">A blocked customer tried to order</h1>
        <p style="margin:6px 0 0;font-size:13px;color:#64748b">The order was refused automatically — nothing was created. This is attempt #{hits} against this block.</p>
      </div>
      <p style="margin:0 0 6px;color:#64748b;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:700">Details they used</p>
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px;margin-bottom:18px">
        {row('Name', used_name)}
        {row('Email', addr.get('email') or '—')}
        {row('Phone', addr.get('phone') or '—')}
        {row('Address', used_addr)}
        {row('Channel', channel_label)}
        {row('Time', datetime.utcnow().strftime('%d %b %Y, %H:%M UTC'))}
      </table>
      <p style="margin:0 0 6px;color:#64748b;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:700">Matched block</p>
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px;background:#fef2f2;border-radius:8px;padding:8px">
        {row('Name', block_name)}
        {row('Email', entry.get('email') or '—')}
        {row('Address', block_addr)}
        {row('Reason', entry.get('reason') or '—')}
        {row('Original order', entry.get('source_order_number') or '—')}
      </table>
      <p style="margin-top:24px;font-size:12px;color:#64748b">Manage blocks at <a href="https://www.ghp-health.com/admin/orders">Admin → Orders → Blocked customers</a>.</p>
    </div>
    """
    try:
        params = {
            'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>',
            'to': [ADMIN_NOTIFY_EMAIL],
            'subject': f'Blocked order attempt · {used_name} · {addr.get("postcode") or addr.get("email") or ""}'.strip(' ·'),
            'html': html,
        }
        res = await asyncio.to_thread(resend.Emails.send, params)
        logger.info(f'blocked-attempt alert sent: {res.get("id")}')
    except Exception as e:
        logger.error(f'blocked-attempt alert failed: {e}')


# --------------------------------------------------------- REFUND CONFIRMATION

async def send_refund_email(order: dict, amount: str, refunded_total: str, full: bool, card: str = '') -> None:
    """Tell the customer a card refund has been issued (Xoala)."""
    if not _init_resend():
        logger.warning('refund email skipped: Resend not configured')
        return
    customer_email = (order.get('shipping_address') or {}).get('email', '')
    if not customer_email or customer_email == 'pending@ghp-health.com':
        return
    order_number = order.get('order_number', '')
    first = (order.get('shipping_address') or {}).get('first_name') or 'there'
    currency = order.get('xoala_currency') or 'GBP'
    sym = {'GBP': '£', 'EUR': '€', 'USD': '$'}.get(currency, f'{currency} ')
    card_line = f' to your card ending <strong>{card.split("•")[-1].strip()}</strong>' if card and card.strip('• ') else ' to the card you paid with'
    heading = 'Your refund is on its way' if full else 'A partial refund is on its way'
    intro = (f"Hi {first}, we've refunded <strong>{sym}{amount}</strong>{card_line} for order <strong>{order_number}</strong>."
             + ('' if full else f' In total <strong>{sym}{refunded_total}</strong> of this order has now been refunded.')
             + ' Refunds usually appear on your statement within 3–5 working days, depending on your bank.')
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #0ea5e9;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#0284c7;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Refund</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">{heading}</h1>
      </div>
      <p style="font-size:14px;line-height:1.6;margin:0 0 18px">{intro}</p>
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px;background:#f0f9ff;border-radius:8px;padding:8px">
        <tr><td style="padding:6px 0;color:#64748b;width:150px">Order</td><td><strong style="font-family:'Courier New',monospace">{order_number}</strong></td></tr>
        <tr><td style="padding:6px 0;color:#64748b">Refund amount</td><td><strong>{sym}{amount}</strong></td></tr>
        <tr><td style="padding:6px 0;color:#64748b">Refunded to</td><td>{card or 'original payment card'}</td></tr>
        <tr><td style="padding:6px 0;color:#64748b">Date</td><td>{datetime.utcnow().strftime('%d %b %Y')}</td></tr>
      </table>
      <p style="margin-top:22px;font-size:12px;color:#64748b;line-height:1.5">If you don't see the refund after 5 working days, reply to this email with your order number and we'll chase it with our payment provider.</p>
    </div>
    """
    try:
        res = await asyncio.to_thread(resend.Emails.send, {
            'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>',
            'to': [customer_email],
            'subject': f'{"Refund" if full else "Partial refund"} issued · {sym}{amount} · order {order_number}',
            'html': html,
        })
        logger.info(f'refund email sent for {order_number}: {res.get("id")}')
    except Exception as e:
        logger.error(f'refund email failed for {order_number}: {e}')


# --------------------------------------------------------- SELF-SERVE COACHING SIGNUP (coach alert)

async def send_coach_self_serve_signup_email(coach: dict, client: dict, plan: dict) -> None:
    if not _init_resend() or not coach or not coach.get('email'):
        return
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:560px;margin:0 auto;padding:24px;color:#0f172a">
      <p style="font-size:11px;letter-spacing:2px;color:#0284c7;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} coaching</p>
      <h1 style="font-size:20px;font-weight:900;margin:6px 0 14px">New client chose a plan in the portal</h1>
      <p style="font-size:14px;line-height:1.6"><strong>{client.get('customer_name') or client.get('customer_email')}</strong> ({client.get('customer_email')}) has selected the <strong>{plan.get('name')}</strong> plan (£{float(plan.get('price_monthly') or 0):.2f}/month) and has been assigned to you.</p>
      <p style="font-size:14px;line-height:1.6">Their portal unlocks automatically once the card payment completes — you'll see them under <strong>Clients</strong> in your coach dashboard. Say hello and set up their first plan.</p>
      <p style="text-align:center;margin:22px 0"><a href="{_site_base()}/coach" style="display:inline-block;background:#0ea5e9;color:#fff;text-decoration:none;font-weight:700;padding:12px 24px;border-radius:6px;font-size:13px;text-transform:uppercase;letter-spacing:1px">Open coach dashboard</a></p>
    </div>
    """
    await asyncio.to_thread(resend.Emails.send, {'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>', 'to': [coach['email']], 'subject': f"New coaching client: {client.get('customer_name') or client.get('customer_email')} ({plan.get('name')})", 'html': html})


# --------------------------------------------------------- PASSWORD RESET

async def send_password_reset_email(user: dict, raw_token: str, ttl_minutes: int) -> None:
    if not _init_resend():
        raise RuntimeError('Email is not configured')
    link = f"{_site_base()}/reset-password?token={raw_token}"
    first = user.get('first_name') or 'there'
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:560px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #0ea5e9;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#0284c7;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME}</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">Reset your password</h1>
      </div>
      <p style="font-size:14px;line-height:1.6">Hi {first},</p>
      <p style="font-size:14px;line-height:1.6">We received a request to reset the password for your {BUSINESS_NAME} account ({user.get('email')}). Click the button below to choose a new one. The link is valid for <strong>{ttl_minutes} minutes</strong>.</p>
      <p style="text-align:center;margin:26px 0">
        <a href="{link}" style="display:inline-block;background:#0ea5e9;color:#fff;text-decoration:none;font-weight:700;padding:14px 28px;border-radius:6px;letter-spacing:1px;text-transform:uppercase;font-size:13px">Choose a new password</a>
      </p>
      <p style="font-size:12px;color:#64748b;line-height:1.6">If the button doesn't work, copy this link into your browser:<br><a href="{link}" style="color:#0284c7;word-break:break-all">{link}</a></p>
      <p style="font-size:12px;color:#64748b;line-height:1.6;margin-top:18px">Didn't request this? You can ignore this email — your password won't change.</p>
    </div>
    """
    res = await asyncio.to_thread(resend.Emails.send, {
        'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>', 'to': [user['email']],
        'subject': f'Reset your {BUSINESS_NAME} password', 'html': html,
    })
    logger.info(f'password reset email sent to {user["email"]}: {res.get("id")}')


# --------------------------------------------------------- CARD PAYMENTS LIVE

async def send_card_live_email(order: dict) -> dict:
    """One-off announcement: card / Apple Pay / Google Pay checkout is live again."""
    if not _init_resend():
        raise RuntimeError('Email is not configured')
    customer_email = (order.get('shipping_address') or {}).get('email', '')
    if not customer_email or customer_email == 'pending@ghp-health.com':
        raise RuntimeError('Order has no customer email')
    first = (order.get('shipping_address') or {}).get('first_name') or 'there'
    site = _site_base()
    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#0f172a">
      <div style="border-bottom:3px solid #0ea5e9;padding-bottom:16px;margin-bottom:20px">
        <p style="font-size:11px;letter-spacing:2px;color:#0284c7;font-weight:700;text-transform:uppercase;margin:0">{BUSINESS_NAME} · Update</p>
        <h1 style="font-size:22px;font-weight:900;margin:6px 0 0">Card payments are back</h1>
      </div>
      <p style="font-size:14px;line-height:1.6;margin:0 0 14px">Hi {first},</p>
      <p style="font-size:14px;line-height:1.6;margin:0 0 18px">Good news — <strong>card payments are now live again on {BUSINESS_NAME}</strong>. You can check out instantly with:</p>
      <table cellpadding="0" cellspacing="0" style="width:100%;font-size:14px;background:#f0f9ff;border-radius:8px;padding:10px 14px;margin-bottom:18px">
        <tr><td style="padding:6px 0">✔ &nbsp;Visa, Mastercard and American Express</td></tr>
        <tr><td style="padding:6px 0">✔ &nbsp;<strong>Apple Pay</strong> and <strong>Google Pay</strong> — one tap on your phone</td></tr>
        <tr><td style="padding:6px 0">✔ &nbsp;Secure 3-D Secure checkout on an encrypted, PCI-compliant page</td></tr>
      </table>
      <p style="font-size:14px;line-height:1.6;margin:0 0 18px">No more waiting on bank transfers or payment links — add to basket, pay by card, and your order is confirmed on the spot. We never see or store your card details.</p>
      <p style="text-align:center;margin:24px 0">
        <a href="{site}" style="display:inline-block;background:#0ea5e9;color:#fff;text-decoration:none;font-weight:700;padding:14px 28px;border-radius:6px;letter-spacing:1px;text-transform:uppercase;font-size:13px">Shop now</a>
      </p>
      <p style="font-size:14px;line-height:1.6;margin:0 0 18px">Thank you for your patience while we moved to a new payment provider — we really appreciate you sticking with us.</p>
      <p style="font-size:14px;line-height:1.6;margin:0">Best regards,<br><strong>{BUSINESS_NAME}</strong></p>
      <p style="margin-top:22px;font-size:11px;color:#64748b;line-height:1.5">All products are supplied strictly for in-vitro laboratory research use only. Not for human or animal consumption.</p>
    </div>
    """
    res = await asyncio.to_thread(resend.Emails.send, {
        'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>',
        'to': [customer_email],
        'subject': 'Card payments are back — Apple Pay, Google Pay & all major cards now live',
        'html': html,
    })
    logger.info(f'card-live email sent to {customer_email}: {res.get("id")}')
    return {'sent_to': customer_email}


# --------------------------------------------------------- AMBASSADOR WELCOME

async def send_ambassador_welcome(user: dict, temp_password: Optional[str] = None) -> Optional[str]:
    """Send a branded welcome email to a newly-created (or re-onboarded)
    ambassador with their login URL, referral code, share link and dashboard.

    Returns the Resend message id on success, None on failure — never raises,
    so a delivery hiccup can't fail the admin's create-ambassador request.

    Args:
        user: The user document (must contain email, ambassador_code, and
              ideally first_name + commission_rate + customer_discount).
        temp_password: If the admin created the account with a fresh password,
                       pass it here to be included in the email so the
                       ambassador doesn't have to guess. Optional.
    """
    if not _init_resend():
        logger.warning('ambassador welcome skipped: RESEND_API_KEY not set')
        return None

    email = (user.get('email') or '').strip()
    if not email:
        logger.warning('ambassador welcome skipped: no email on user record')
        return None

    first_name = (user.get('first_name') or '').strip()
    greeting = f'Welcome, {first_name}!' if first_name else 'Welcome to the team!'
    code = (user.get('ambassador_code') or '').strip().upper()
    commission = float(user.get('commission_rate') or 0)
    discount = float(user.get('customer_discount') or 0)
    login_url = f'{BUSINESS_URL}/login'
    dashboard_url = f'{BUSINESS_URL}/ambassador'
    share_url = f'{BUSINESS_URL}/?ref={code}' if code else BUSINESS_URL

    password_block = ''
    if temp_password:
        password_block = f"""
            <tr>
              <td style="padding:6px 0;color:#64748b;width:140px;">Temporary password</td>
              <td style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">
                <span style="background:#fef3c7;padding:2px 8px;border-radius:4px;color:#92400e;">{temp_password}</span>
              </td>
            </tr>
            <tr>
              <td colspan="2" style="padding:4px 0 0 0;font-size:11px;color:#94a3b8;">
                Please change this after your first login.
              </td>
            </tr>
        """

    html = f"""
<div style="font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;background:#f8fafc;padding:24px;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.04);">
    <div style="background:#0f172a;color:#ffffff;padding:24px 28px;">
      <table role="presentation" width="100%" style="border-collapse:collapse;">
        <tr>
          <td valign="middle" style="width:56px;">
            <img src="{LOGO_URL}" alt="{BUSINESS_NAME}" width="48" height="48" style="display:block;border-radius:6px;" />
          </td>
          <td valign="middle" style="padding-left:14px;">
            <div style="font-size:20px;font-weight:800;letter-spacing:0.5px;">{BUSINESS_NAME}</div>
            <div style="font-size:11px;color:#94a3b8;letter-spacing:1px;text-transform:uppercase;margin-top:2px;">Ambassador Programme</div>
          </td>
        </tr>
      </table>
    </div>

    <div style="padding:32px 28px;color:#0f172a;">
      <h1 style="margin:0 0 8px 0;font-size:24px;font-weight:900;">{greeting}</h1>
      <p style="margin:0 0 20px 0;font-size:15px;color:#475569;line-height:1.55;">
        You're set up as a {BUSINESS_NAME} ambassador. Your dashboard, referral
        code and commission tracking are ready to go.
      </p>

      <!-- Referral code card -->
      <div style="background:linear-gradient(135deg,#f0f9ff 0%,#e0f2fe 100%);border:1px solid #bae6fd;border-radius:10px;padding:20px;margin-bottom:24px;text-align:center;">
        <p style="margin:0 0 8px 0;font-size:11px;color:#0369a1;letter-spacing:2px;text-transform:uppercase;font-weight:800;">Your referral code</p>
        <div style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:28px;font-weight:900;color:#0c4a6e;letter-spacing:3px;margin:4px 0 10px 0;">{code or '—'}</div>
        <p style="margin:0;font-size:12px;color:#0369a1;">
          Customers using your code get <strong>{discount:.0f}% off</strong> · You earn <strong>{commission:.0f}% commission</strong>
        </p>
      </div>

      <!-- Login credentials -->
      <h2 style="margin:0 0 12px 0;font-size:14px;font-weight:800;letter-spacing:0.5px;text-transform:uppercase;color:#0f172a;">Log in to your portal</h2>
      <table role="presentation" style="border-collapse:collapse;font-size:14px;margin-bottom:16px;">
        <tr>
          <td style="padding:6px 0;color:#64748b;width:140px;">Login URL</td>
          <td><a href="{login_url}" style="color:#0284c7;text-decoration:none;">{login_url}</a></td>
        </tr>
        <tr>
          <td style="padding:6px 0;color:#64748b;">Email</td>
          <td style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">{email}</td>
        </tr>
        {password_block}
      </table>

      <div style="margin:24px 0;">
        <a href="{login_url}" style="display:inline-block;background:#0284c7;color:#ffffff;font-weight:800;text-transform:uppercase;letter-spacing:0.6px;font-size:13px;padding:12px 24px;border-radius:6px;text-decoration:none;">Log in to your dashboard →</a>
      </div>

      <!-- Share section -->
      <div style="background:#f8fafc;border-left:3px solid #10b981;padding:14px 16px;margin:24px 0;border-radius:4px;">
        <p style="margin:0 0 6px 0;font-size:11px;color:#059669;letter-spacing:1px;text-transform:uppercase;font-weight:800;">Share your link</p>
        <p style="margin:0 0 8px 0;font-size:13px;color:#334155;line-height:1.5;">
          Send this link to friends and followers — orders through it are automatically tracked to you.
        </p>
        <a href="{share_url}" style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:#0284c7;word-break:break-all;">{share_url}</a>
      </div>

      <!-- What to expect -->
      <h2 style="margin:24px 0 12px 0;font-size:14px;font-weight:800;letter-spacing:0.5px;text-transform:uppercase;color:#0f172a;">What's in your dashboard</h2>
      <ul style="margin:0 0 16px 0;padding-left:20px;color:#475569;font-size:14px;line-height:1.6;">
        <li>Every order placed with your code — live tracking</li>
        <li>Commission earned to date + pending payout balance</li>
        <li>Payout history once we've settled with you</li>
        <li>Your unique share link and referral analytics</li>
      </ul>

      <p style="margin:24px 0 0 0;font-size:13px;color:#64748b;line-height:1.55;">
        Any questions? Just reply to this email or write to
        <a href="mailto:{ADMIN_NOTIFY_EMAIL}" style="color:#0284c7;">{ADMIN_NOTIFY_EMAIL}</a>.
      </p>
    </div>

    <div style="background:#f1f5f9;padding:16px 28px;font-size:11px;color:#94a3b8;text-align:center;line-height:1.6;">
      {BUSINESS_NAME} · Products supplied strictly for laboratory research use only.<br/>
      This email was sent because you were added as a {BUSINESS_NAME} ambassador.
    </div>
  </div>
</div>
""".strip()

    try:
        params = {
            'from': f'{BUSINESS_NAME} <{FROM_EMAIL}>',
            'to': [email],
            'reply_to': [ADMIN_NOTIFY_EMAIL],
            'subject': f"You're in — welcome to the {BUSINESS_NAME} ambassador programme",
            'html': html,
        }
        res = await asyncio.to_thread(resend.Emails.send, params)
        msg_id = res.get('id')
        logger.info(f'ambassador welcome sent to {email} · id={msg_id}')
        return msg_id
    except Exception as e:
        logger.error(f'ambassador welcome failed for {email}: {e}')
        return None

