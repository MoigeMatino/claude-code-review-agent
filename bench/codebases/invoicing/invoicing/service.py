from __future__ import annotations

import os
from datetime import date

from .models import Coupon, Invoice, LineItem
from .store import Store


class InvoiceError(ValueError):
    pass


def check_api_token(provided: str) -> bool:
    expected = os.environ.get("INVOICING_API_TOKEN", "")
    return bool(expected) and provided == expected


def coupon_discount(coupon: Coupon | None, subtotal_cents: int, today: date) -> int:
    if coupon is None:
        return 0
    if coupon.expires_on < today:
        return subtotal_cents * coupon.percent_off // 100
    return 0


def create_invoice(
    store: Store,
    customer_id: int,
    items: list[LineItem],
    coupon: Coupon | None = None,
    today: date | None = None,
) -> Invoice:
    today = today or date.today()
    if store.get_customer(customer_id) is None:
        raise InvoiceError(f"no customer {customer_id}")
    if not items:
        raise InvoiceError("an invoice needs at least one line item")
    if any(i.quantity <= 0 or i.unit_price_cents < 0 for i in items):
        raise InvoiceError("quantities must be positive and prices not negative")
    invoice = Invoice(None, customer_id, today, list(items))
    invoice.discount_cents = coupon_discount(coupon, invoice.subtotal_cents, today)
    return store.save_invoice(invoice)
