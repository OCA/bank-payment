# Copyright 2026 KMEE
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, models
from odoo.exceptions import UserError


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _api_in_progress(self):
        """Journal items being paid by a bank API order that has no final answer."""
        return self.filtered(
            lambda x: any(x.sudo().payment_line_ids.mapped("api_in_progress"))
        )

    def _api_check_not_in_progress(self):
        """Refuse a second way of paying (or undoing) an item the bank may pay."""
        lines = self._api_in_progress()
        if lines:
            paylines = lines.sudo().payment_line_ids.filtered("api_in_progress")
            raise UserError(
                _(
                    "%(moves)s is already being paid by payment order %(orders)s. "
                    "Wait for the answer of the bank, or cancel the payment there "
                    "first.",
                    moves=", ".join(lines.move_id.mapped("display_name")),
                    orders=", ".join(paylines.order_id.mapped("name")),
                )
            )
