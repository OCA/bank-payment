# Copyright 2026 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class AccountPaymentLineCreate(models.TransientModel):
    _inherit = "account.payment.line.create"

    payment_method_code = fields.Char(related="order_id.payment_method_id.code")
    sepa_scheme = fields.Selection(
        selection="_selection_sepa_scheme",
        string="SEPA Scheme",
        help="Only propose the journal items to be debited with a mandate of this "
        "scheme, as the SEPA rules don't allow to mix schemes in the same file. "
        "Keep empty to propose all of them.",
    )

    @api.model
    def _selection_sepa_scheme(self):
        return self.env["account.banking.mandate"]._fields["scheme"].selection

    @api.model
    def default_get(self, field_list):
        res = super().default_get(field_list)
        order = self.env["account.payment.order"].browse(res.get("order_id"))
        if order.payment_method_id.code == "sepa_direct_debit":
            schemes = set(order.payment_line_ids.mandate_id.mapped("scheme"))
            if len(schemes) == 1:
                res["sepa_scheme"] = schemes.pop()
        return res

    @api.depends("sepa_scheme")
    def _compute_move_line_domain(self):
        res = super()._compute_move_line_domain()
        if (
            self.sepa_scheme
            and self.order_id.payment_method_id.code == "sepa_direct_debit"
        ):
            # Same mandate the payment line will get: the one of the invoice,
            # else a valid one of the partner
            mandates = self.env["account.banking.mandate"].search(
                [
                    ("scheme", "=", self.sepa_scheme),
                    ("state", "=", "valid"),
                    ("company_id", "=", self.order_id.company_id.id),
                ]
            )
            self.move_line_domain = self.move_line_domain + [
                "|",
                ("move_id.mandate_id.scheme", "=", self.sepa_scheme),
                "&",
                ("move_id.mandate_id", "=", False),
                ("partner_id", "in", mandates.partner_id.ids),
            ]
        return res
