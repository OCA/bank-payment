# Copyright 2013-2015 Tecnativa - Pedro M. Baeza
# Copyright 2017 Tecnativa - Vicent Cubells
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import fields
from odoo.tests import Form
from odoo.tools import mute_logger

from odoo.addons.account_payment_purchase.tests.test_account_payment_purchase import (
    TestAccountPaymentPurchase,
)


class TestAccountPaymentPurchaseStock(TestAccountPaymentPurchase):
    def _new_bill_form(self):
        return Form(
            self.env["account.move"].with_context(
                default_partner_id=self.partner.id, default_move_type="in_invoice"
            )
        )

    def _select_purchase(self, invoice_form, purchase):
        invoice_form.purchase_vendor_bill_id = self.env["purchase.bill.union"].browse(
            -purchase.id
        )

    def test_purchase_stock_order_invoicing(self):
        self.purchase.onchange_partner_id()
        self.purchase.button_confirm()
        picking = self.purchase.picking_ids[0]
        picking.action_confirm()
        picking.button_validate()

        invoice_form = self._new_bill_form()
        with mute_logger("odoo.tests.form.onchange"):
            self._select_purchase(invoice_form, self.purchase)
        self.assertEqual(invoice_form.payment_mode_id, self.payment_mode)

    def test_picking_from_purchase_order_invoicing(self):
        # Test payment mode
        stockable_product = self.env["product.product"].create(
            {"name": "Test stockable product", "type": "consu", "is_storable": True}
        )
        self.purchase.order_line[0].product_id = stockable_product
        self.purchase.button_confirm()
        picking = self.purchase.picking_ids[0]
        picking.action_confirm()
        picking.button_validate()

        invoice_form = self._new_bill_form()
        with mute_logger("odoo.tests.form.onchange"):
            self._select_purchase(invoice_form, self.purchase)
        self.assertEqual(invoice_form.payment_mode_id, self.payment_mode)
        purchase2 = self.purchase.copy()
        payment_mode2 = self.payment_mode.copy()
        purchase2.payment_mode_id = payment_mode2
        purchase2.button_confirm()
        picking = purchase2.picking_ids[0]
        picking.action_confirm()
        picking.button_validate()
        with self.assertLogs("odoo.tests.form.onchange", "WARNING") as logs:
            self._select_purchase(invoice_form, purchase2)
        self.assertIn("different payment mode", logs.output[0])

    def test_picking_from_purchase_order_invoicing_bank(self):
        # Test partner_bank
        stockable_product = self.env["product.product"].create(
            {"name": "Test stockable product", "type": "consu", "is_storable": True}
        )
        self.purchase.order_line[0].product_id = stockable_product
        self.purchase.supplier_partner_bank_id = self.bank
        self.purchase.button_confirm()
        picking = self.purchase.picking_ids[0]
        picking.action_confirm()
        picking.button_validate()

        invoice_form = self._new_bill_form()
        with mute_logger("odoo.tests.form.onchange"):
            self._select_purchase(invoice_form, self.purchase)
        self.assertEqual(invoice_form.partner_bank_id, self.bank)
        purchase2 = self.purchase.copy()
        purchase2.supplier_partner_bank_id = self.bank2
        purchase2.button_confirm()
        picking = purchase2.picking_ids[0]
        picking.action_confirm()
        picking.button_validate()
        with self.assertLogs("odoo.tests.form.onchange", "WARNING") as logs:
            self._select_purchase(invoice_form, purchase2)
        self.assertIn("different supplier bank", logs.output[0])

    def _run_buy(self, product, origin, extra_values=None):
        route = self.env.ref("purchase_stock.route_warehouse0_buy")
        rule = self.env["stock.rule"].search([("route_id", "=", route.id)], limit=1)
        rule._run_buy(
            procurements=[
                (
                    self.env["stock.rule"].Procurement(
                        product,
                        1,
                        product.uom_id,
                        self.env["stock.location"].search([], limit=1),
                        "Procurement order test",
                        origin,
                        rule.company_id,
                        {
                            "company_id": rule.company_id,
                            "date_planned": fields.Datetime.now(),
                            **(extra_values or {}),
                        },
                    ),
                    rule,
                )
            ]
        )
        return self.env["purchase.order"].search([("origin", "=", origin)])

    def test_stock_rule_buy_payment_mode(self):
        purchase = self._run_buy(self.mto_product, "Test")
        self.assertEqual(purchase.payment_mode_id, self.payment_mode)
        self.assertEqual(purchase.supplier_partner_bank_id, self.bank)

    def test_stock_rule_buy_procurement_partner_without_seller(self):
        product = self.env["product.product"].create(
            {"name": "Test product without vendor", "uom_id": self.uom_id}
        )
        purchase = self._run_buy(
            product, "Test no seller", {"procurement_partner": self.partner}
        )
        self.assertEqual(purchase.partner_id, self.partner)
        self.assertEqual(purchase.payment_mode_id, self.payment_mode)
