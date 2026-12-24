from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Customer:
    id: int
    name: str
    email: str


@dataclass(frozen=True)
class LineItem:
    description: str
    quantity: int
    unit_price_cents: int

    @property
    def total_cents(self) -> int:
        return self.quantity * self.unit_price_cents


@dataclass(frozen=True)
class Coupon:
    code: str
    percent_off: int
    expires_on: date


@dataclass
class Invoice:
    id: int | None
    customer_id: int
    issued_on: date
    items: list[LineItem] = field(default_factory=list)
    discount_cents: int = 0

    @property
    def subtotal_cents(self) -> int:
        return sum(item.total_cents for item in self.items)

    @property
    def total_cents(self) -> int:
        return max(self.subtotal_cents - self.discount_cents, 0)
