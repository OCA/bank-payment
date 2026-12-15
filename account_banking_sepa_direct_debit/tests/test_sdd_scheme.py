# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields

from .test_sdd import TestSDDBase


class TestSDDScheme(TestSDDBase):
    def setUp(self):
        super().setUp()
        self.mandate2.scheme = "B2B"
        self.mandate12.scheme = "CORE"
        self.invoice_b2b = self.create_invoice(
            self.partner_agrolait.id, self.mandate2, 42.0
        )
        self.invoice_core = self.create_invoice(
            self.partner_c2c.id, self.mandate12, 11.0
        )

    def _receivable_line(self, invoice):
        return invoice.line_ids.filtered(
            lambda line: line.account_id.account_type == "asset_receivable"
        )

    def _add_to_order(self, invoices):
        for invoice in invoices:
            action = invoice.create_account_payment_line()
        return self.payment_order_model.browse(action["res_id"])

    def _line_create_wizard(self, order, scheme=False):
        return (
            self.env["account.payment.line.create"]
            .with_context(active_model="account.payment.order", active_id=order.id)
            .create(
                {
                    "date_type": "move",
                    "filter_date": fields.Date.today(),
                    "sepa_scheme": scheme,
                }
            )
        )

    def test_mixed_schemes_warning(self):
        order = self._add_to_order(self.invoice_b2b + self.invoice_core)
        self.assertIn("(CORE)", order.sepa_mixed_schemes_msg)
        self.assertIn("(B2B)", order.sepa_mixed_schemes_msg)
        self.assertIn(self.invoice_core.name, order.sepa_mixed_schemes_msg)
        # Only a warning, as some banks accept files with both schemes
        order.draft2open()
        order.open2generated()
        self.assertEqual(order.state, "generated")
        order.action_cancel()
        order.cancel2draft()
        order.payment_line_ids.filtered(
            lambda line: line.mandate_id.scheme == "B2B"
        ).unlink()
        self.assertFalse(order.sepa_mixed_schemes_msg)

    def test_mixed_schemes_warning_mandate_changed(self):
        self.mandate2.scheme = "CORE"
        order = self._add_to_order(self.invoice_b2b + self.invoice_core)
        self.assertFalse(order.sepa_mixed_schemes_msg)
        self.mandate2.scheme = "B2B"
        self.assertTrue(order.sepa_mixed_schemes_msg)

    def test_line_create_wizard_scheme_filter(self):
        order = self.payment_order_model.create(
            {"payment_type": "inbound", "payment_mode_id": self.payment_mode.id}
        )
        wizard = self._line_create_wizard(order)
        wizard.populate()
        self.assertIn(self._receivable_line(self.invoice_core), wizard.move_line_ids)
        self.assertIn(self._receivable_line(self.invoice_b2b), wizard.move_line_ids)
        wizard.sepa_scheme = "CORE"
        wizard.populate()
        self.assertIn(self._receivable_line(self.invoice_core), wizard.move_line_ids)
        self.assertNotIn(self._receivable_line(self.invoice_b2b), wizard.move_line_ids)
        wizard.create_payment_lines()
        # A new wizard proposes the scheme of the lines already in the order
        wizard = self.env["account.payment.line.create"].with_context(
            active_model="account.payment.order", active_id=order.id
        )
        self.assertEqual(wizard.default_get(["sepa_scheme"])["sepa_scheme"], "CORE")

    def test_line_create_wizard_partner_mandate(self):
        # Without a mandate on the invoice, the payment line gets a valid mandate
        # of the partner
        self.invoice_b2b.mandate_id = False
        order = self.payment_order_model.create(
            {"payment_type": "inbound", "payment_mode_id": self.payment_mode.id}
        )
        wizard = self._line_create_wizard(order, "B2B")
        wizard.populate()
        self.assertIn(self._receivable_line(self.invoice_b2b), wizard.move_line_ids)
        self.assertNotIn(self._receivable_line(self.invoice_core), wizard.move_line_ids)
        wizard.sepa_scheme = "CORE"
        wizard.populate()
        self.assertNotIn(self._receivable_line(self.invoice_b2b), wizard.move_line_ids)
        self.assertIn(self._receivable_line(self.invoice_core), wizard.move_line_ids)
