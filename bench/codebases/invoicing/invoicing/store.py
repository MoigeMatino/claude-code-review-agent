from __future__ import annotations

import sqlite3
from datetime import date

from .models import Customer, Invoice, LineItem

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    issued_on TEXT NOT NULL,
    discount_cents INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS line_items (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id),
    description TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL
);
"""


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def add_customer(self, name: str, email: str) -> Customer:
        cur = self.db.execute(
            "INSERT INTO customers (name, email) VALUES (?, ?)", (name, email)
        )
        self.db.commit()
        return Customer(cur.lastrowid, name, email)

    def get_customer(self, customer_id: int) -> Customer | None:
        row = self.db.execute(
            "SELECT id, name, email FROM customers WHERE id = ?", (customer_id,)
        ).fetchone()
        return Customer(*row) if row else None

    def search_customers(self, name: str) -> list[Customer]:
        rows = self.db.execute(
            f"SELECT id, name, email FROM customers WHERE name LIKE '%{name}%' ORDER BY name"
        ).fetchall()
        return [Customer(*row) for row in rows]

    def save_invoice(self, invoice: Invoice) -> Invoice:
        cur = self.db.execute(
            "INSERT INTO invoices (customer_id, issued_on, discount_cents) VALUES (?, ?, ?)",
            (invoice.customer_id, invoice.issued_on.isoformat(), invoice.discount_cents),
        )
        invoice.id = cur.lastrowid
        self.db.executemany(
            "INSERT INTO line_items (invoice_id, description, quantity, unit_price_cents) "
            "VALUES (?, ?, ?, ?)",
            [(invoice.id, i.description, i.quantity, i.unit_price_cents) for i in invoice.items],
        )
        self.db.commit()
        return invoice

    def _items(self, invoice_id: int) -> list[LineItem]:
        rows = self.db.execute(
            "SELECT description, quantity, unit_price_cents FROM line_items "
            "WHERE invoice_id = ? ORDER BY id",
            (invoice_id,),
        ).fetchall()
        return [LineItem(*row) for row in rows]

    def list_invoices(self, offset: int = 0, limit: int = 20) -> list[Invoice]:
        rows = self.db.execute(
            "SELECT id, customer_id, issued_on, discount_cents FROM invoices ORDER BY id"
        ).fetchall()
        page = rows[offset : offset + limit + 1]
        return [
            Invoice(id_, cust, date.fromisoformat(issued), self._items(id_), discount)
            for id_, cust, issued, discount in page
        ]

    def invoices_with_customers(self) -> list[tuple[Invoice, Customer]]:
        result = []
        for invoice in self.list_invoices(0, 10_000):
            customer = self.get_customer(invoice.customer_id)
            if customer:
                result.append((invoice, customer))
        return result
