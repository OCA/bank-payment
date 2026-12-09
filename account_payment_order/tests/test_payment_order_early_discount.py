# Copyright 2026 Michael Tietz (MT Software) <mtietz@mt-software.de>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("-at_install", "post_install")
class TestPaymentOrderEarlyDiscount(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.env.user.groups_id |= cls.env.ref(
            "account_payment_order.group_account_payment"
        )
        cls.today = fields.Date.context_today(cls.env.user)
        cls.bank_journal = cls.company_data["default_journal_bank"]
        cls.partner = cls.env["res.partner"].create({"name": "Test Partner"})
        cls.pay_term_epd = cls.env["account.payment.term"].create(
            {
                "name": "2% discount within 10 days, net 30 days",
                "company_id": cls.company.id,
                "early_discount": True,
                "discount_percentage": 2,
                "discount_days": 10,
                "early_pay_discount_computation": "included",
                "line_ids": [
                    Command.create(
                        {"value": "percent", "value_amount": 100, "nb_days": 30}
                    )
                ],
            }
        )
        cls.mode_out = cls.env["account.payment.mode"].create(
            {
                "name": "Test Credit Transfer to Suppliers",
                "company_id": cls.company.id,
                "bank_account_link": "fixed",
                "fixed_journal_id": cls.bank_journal.id,
                "default_date_prefered": "due",
                "early_payment_discount": True,
                "payment_method_id": cls.env.ref(
                    "account.account_payment_method_manual_out"
                ).id,
            }
        )
        cls.mode_in = cls.env["account.payment.mode"].create(
            {
                "name": "Test Direct Debit of Customers",
                "company_id": cls.company.id,
                "bank_account_link": "fixed",
                "fixed_journal_id": cls.bank_journal.id,
                "default_date_prefered": "due",
                "early_payment_discount": True,
                "no_debit_before_maturity": True,
                "payment_method_id": cls.env.ref(
                    "account.account_payment_method_manual_in"
                ).id,
            }
        )

    def _create_invoice(self, move_type="in_invoice", price=100.0, taxes=None):
        invoice = self.env["account.move"].create(
            {
                "move_type": move_type,
                "partner_id": self.partner.id,
                "ref": "REF",
                "invoice_date": self.today,
                "invoice_payment_term_id": self.pay_term_epd.id,
                "payment_mode_id": (
                    self.mode_out if move_type == "in_invoice" else self.mode_in
                ).id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "name": "Service",
                            "quantity": 1.0,
                            "price_unit": price,
                            "tax_ids": [Command.set(taxes.ids if taxes else [])],
                        }
                    )
                ],
            }
        )
        invoice.action_post()
        return invoice

    def _add_to_payment_order(self, invoices):
        action = invoices.create_account_payment_line()
        order = self.env["account.payment.order"].browse(action["res_id"])
        self.assertEqual(len(order), 1)
        return order

    def _upload(self, order):
        order.draft2open()
        order.open2generated()
        order.generated2uploaded()
        self.assertEqual(order.state, "uploaded")

    def _register_payment(self, invoice, amount):
        wizard = (
            self.env["account.payment.register"]
            .with_context(active_model="account.move", active_ids=invoice.ids)
            .create({"payment_date": self.today, "journal_id": self.bank_journal.id})
        )
        wizard.amount = amount
        wizard._onchange_amount()
        return wizard._create_payments()

    def test_outbound_discount_applied(self):
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        line = order.payment_line_ids
        self.assertEqual(line.amount_currency, 100.0)
        order.draft2open()
        self.assertEqual(line.date, self.today + timedelta(days=10))
        self.assertEqual(line.amount_currency, 98.0)
        self.assertEqual(line.early_payment_discount, 2.0)
        self.assertEqual(order.total_company_currency, 98.0)
        payment = order.payment_ids
        self.assertEqual(payment.amount, 98.0)
        order.open2generated()
        order.generated2uploaded()
        discount_line = payment.move_id.line_ids.filtered(
            lambda ml: ml.account_id
            == self.company.account_journal_early_pay_discount_gain_account_id
        )
        self.assertEqual(discount_line.balance, -2.0)
        self.assertTrue(invoice.line_ids.filtered("date_maturity").reconciled)
        self.assertEqual(invoice.amount_residual, 0.0)

    def test_outbound_discount_included_taxes(self):
        tax = self.company_data["default_tax_purchase"]
        invoice = self._create_invoice(taxes=tax)
        total = invoice.amount_total
        order = self._add_to_payment_order(invoice)
        self._upload(order)
        line = order.payment_line_ids
        self.assertAlmostEqual(line.early_payment_discount, total * 0.02)
        self.assertAlmostEqual(order.payment_ids.amount, total * 0.98)
        # The discount reduces the deductible tax
        tax_line = order.payment_ids.move_id.line_ids.filtered("tax_line_id")
        self.assertTrue(tax_line)
        self.assertEqual(invoice.amount_residual, 0.0)

    def test_outbound_discount_grouped(self):
        invoices = self._create_invoice() + self._create_invoice(price=200.0)
        order = self._add_to_payment_order(invoices)
        self._upload(order)
        self.assertEqual(len(order.payment_ids), 1)
        self.assertEqual(order.payment_ids.amount, 294.0)
        self.assertEqual(sum(invoices.mapped("amount_residual")), 0.0)

    def test_outbound_discount_disabled(self):
        self.mode_out.early_payment_discount = False
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.draft2open()
        line = order.payment_line_ids
        self.assertEqual(line.date, self.today + timedelta(days=30))
        self.assertEqual(line.amount_currency, 100.0)
        self.assertFalse(line.early_payment_discount)
        self.assertEqual(order.payment_ids.amount, 100.0)

    def test_outbound_after_discount_date(self):
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.write(
            {
                "date_prefered": "fixed",
                "date_scheduled": self.today + timedelta(days=11),
            }
        )
        self._upload(order)
        self.assertEqual(order.payment_line_ids.amount_currency, 100.0)
        self.assertFalse(order.payment_line_ids.early_payment_discount)
        self.assertEqual(order.payment_ids.amount, 100.0)
        self.assertEqual(invoice.amount_residual, 0.0)

    def test_outbound_partial_amount(self):
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.payment_line_ids.amount_currency = 50.0
        self._upload(order)
        self.assertEqual(order.payment_line_ids.amount_currency, 50.0)
        self.assertEqual(order.payment_line_ids.date, invoice.invoice_date_due)
        self.assertFalse(order.payment_line_ids.early_payment_discount)
        self.assertEqual(invoice.amount_residual, 50.0)

    def test_outbound_discount_expired_after_confirmation(self):
        def generate(order):
            return str(order.payment_ids.amount).encode(), "test.txt"

        expired = freeze_time(self.today + timedelta(days=11))
        # Expired before the file is generated: full amount in the file
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.draft2open()
        with expired, patch.object(type(order), "generate_payment_file", generate):
            action = order.open2generated()
            order.generated2uploaded()
        self.assertEqual(
            self.env["ir.attachment"].browse(action["res_id"]).raw, b"100.0"
        )
        self.assertEqual(invoice.amount_residual, 0.0)
        # Expired after generation: the generated amounts are booked
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.draft2open()
        order.open2generated()
        with expired:
            order.generated2uploaded()
        self.assertEqual(order.payment_ids.amount, 98.0)
        self.assertEqual(invoice.amount_residual, 0.0)

    def test_expired_discount_with_individually_posted_payment(self):
        self.mode_out.group_lines = False
        invoices = self._create_invoice() + self._create_invoice(price=200.0)
        order = self._add_to_payment_order(invoices)
        order.draft2open()
        posted = order.payment_ids.filtered(lambda payment: payment.amount == 98.0)
        posted.action_post()
        move = posted.move_id
        self.assertEqual(move.state, "posted")
        with freeze_time(self.today + timedelta(days=11)):
            order.open2generated()
            self.assertIn(posted, order.payment_ids)
            self.assertEqual(posted.move_id, move)
            self.assertEqual(move.state, "posted")
            self.assertEqual(posted.amount, 98.0)
            self.assertEqual(posted.payment_line_ids.early_payment_discount, 2.0)
            draft = order.payment_ids - posted
            self.assertEqual(draft.amount, 200.0)
            self.assertEqual(draft.state, "draft")
            self.assertFalse(draft.payment_line_ids.early_payment_discount)
            order.generated2uploaded()
        self.assertEqual(invoices.mapped("amount_residual"), [0.0, 0.0])

    def test_outbound_settled_meanwhile(self):
        # Settled after confirmation: the file is not generated
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.draft2open()
        self._register_payment(invoice, 40.0)
        with self.assertRaisesRegex(UserError, "remaining amount"), self.cr.savepoint():
            order.open2generated()
        # Settled before confirmation: the order is not confirmed
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        self._register_payment(invoice, 40.0)
        with self.assertRaisesRegex(UserError, "remaining amount"), self.cr.savepoint():
            order.draft2open()

    def test_outbound_cancel_restores_amount(self):
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        self._upload(order)
        order.action_uploaded_cancel()
        self.assertEqual(invoice.amount_residual, 100.0)
        order.cancel2draft()
        line = order.payment_line_ids
        self.assertEqual(line.amount_currency, 100.0)
        self.assertFalse(line.early_payment_discount)
        order.draft2open()
        self.assertEqual(line.amount_currency, 98.0)
        self.assertEqual(line.early_payment_discount, 2.0)

    def test_outbound_discount_cancel_before_posting(self):
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.draft2open()
        payment = order.payment_ids
        # The journal entry with the discount is only created when posting
        self.assertEqual(payment.state, "draft")
        self.assertFalse(payment.move_id)
        order.action_cancel()
        self.assertEqual(payment.state, "canceled")

    def test_outbound_discount_payment_posted_directly(self):
        invoice = self._create_invoice()
        order = self._add_to_payment_order(invoice)
        order.draft2open()
        payment = order.payment_ids
        payment.action_post()
        discount_line = payment.move_id.line_ids.filtered(
            lambda ml: ml.account_id
            == self.company.account_journal_early_pay_discount_gain_account_id
        )
        self.assertEqual(payment.move_id.state, "posted")
        self.assertEqual(discount_line.balance, -2.0)
        # Uploading the order does not book the discount a second time
        order.open2generated()
        order.generated2uploaded()
        self.assertEqual(len(payment.move_id.line_ids), 3)
        self.assertEqual(invoice.amount_residual, 0.0)

    def test_line_create_wizard_discount_date(self):
        invoice = self._create_invoice()
        order = self.env["account.payment.order"].create(
            {"payment_type": "outbound", "payment_mode_id": self.mode_out.id}
        )

        def populate():
            wizard = (
                self.env["account.payment.line.create"]
                .with_context(active_model="account.payment.order", active_id=order.id)
                .create(
                    {
                        "date_type": "due",
                        "filter_date": self.today + timedelta(days=15),
                        "partner_ids": [Command.set(self.partner.ids)],
                    }
                )
            )
            wizard.populate()
            return wizard.move_line_ids

        payment_term_line = invoice.line_ids.filtered("date_maturity")
        self.assertEqual(populate(), payment_term_line)
        self.mode_out.early_payment_discount = False
        self.assertFalse(populate())
        self.mode_out.early_payment_discount = True
        self._register_payment(invoice, 40.0)
        self.assertFalse(populate())

    def test_inbound_discount_no_debit_before_maturity(self):
        invoice = self._create_invoice(move_type="out_invoice")
        order = self._add_to_payment_order(invoice)
        self.assertEqual(order.payment_type, "inbound")
        self._upload(order)
        line = order.payment_line_ids
        self.assertEqual(line.date, self.today + timedelta(days=10))
        self.assertEqual(line.amount_currency, 98.0)
        self.assertEqual(order.payment_ids.amount, 98.0)
        discount_line = order.payment_ids.move_id.line_ids.filtered(
            lambda ml: ml.account_id
            == self.company.account_journal_early_pay_discount_loss_account_id
        )
        self.assertEqual(discount_line.balance, 2.0)
        self.assertEqual(invoice.amount_residual, 0.0)
