from datetime import date

import pytest

from invoicing.models import LineItem
from invoicing.service import InvoiceError, create_invoice
from invoicing.store import Store


@pytest.fixture
def store():
    return Store()


def test_creates_an_invoice_with_its_total(store):
    customer = store.add_customer("Amina", "amina@example.com")
    invoice = create_invoice(
        store, customer.id, [LineItem("Consulting", 3, 5000), LineItem("Report", 1, 2500)],
        today=date(2026, 3, 1),
    )
    assert invoice.id is not None
    assert invoice.total_cents == 17500


def test_rejects_an_unknown_customer(store):
    with pytest.raises(InvoiceError):
        create_invoice(store, 99, [LineItem("x", 1, 100)])


def test_rejects_an_empty_invoice(store):
    customer = store.add_customer("Brian", "brian@example.com")
    with pytest.raises(InvoiceError):
        create_invoice(store, customer.id, [])


def test_finds_customers_by_name(store):
    store.add_customer("Wanjiru Kamau", "w@example.com")
    store.add_customer("Otieno", "o@example.com")
    assert [c.name for c in store.search_customers("Kamau")] == ["Wanjiru Kamau"]


def test_invoices_come_back_with_their_customers(store):
    customer = store.add_customer("Chebet", "c@example.com")
    create_invoice(store, customer.id, [LineItem("Audit", 1, 9000)])
    [(invoice, who)] = store.invoices_with_customers()
    assert who.name == "Chebet" and invoice.total_cents == 9000
