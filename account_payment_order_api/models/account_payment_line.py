# Copyright 2026 KMEE
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models

from .account_payment_api_line import FINAL_STATES


class AccountPaymentLine(models.Model):
    _inherit = "account.payment.line"

    api_line_ids = fields.One2many(
        comodel_name="account.payment.api.line",
        inverse_name="payment_line_id",
        readonly=True,
    )
    api_in_progress = fields.Boolean(
        compute="_compute_api_in_progress",
        compute_sudo=True,
        help="The order is confirmed and the bank did not give a final answer yet: "
        "the journal item cannot be paid in another way.",
    )

    @api.depends(
        "order_id.state",
        "order_id.payment_type",
        "order_id.payment_mode_id.api_provider",
        "api_line_ids.state",
    )
    def _compute_api_in_progress(self):
        for payline in self:
            order = payline.order_id
            payline.api_in_progress = (
                order.state == "open"
                and order.payment_type == "outbound"
                and bool(order.payment_mode_id.api_provider)
                and not any(x.state in FINAL_STATES for x in payline.api_line_ids)
            )

    @api.model_create_multi
    def create(self, vals_list):
        order_ids = {vals.get("order_id") for vals in vals_list} - {None, False}
        self.env["account.payment.order"].browse(
            list(order_ids)
        )._api_check_lines_editable()
        return super().create(vals_list)

    def write(self, vals):
        (
            self.order_id | self.order_id.browse(vals.get("order_id") or ())
        )._api_check_lines_editable()
        return super().write(vals)

    def unlink(self):
        self.order_id._api_check_lines_editable()
        return super().unlink()
