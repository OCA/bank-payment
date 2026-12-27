# Copyright 2026 KMEE
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, models


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    @api.model
    def default_get(self, fields_list):
        """Leave out the items a bank API order is paying (other installments of
        the same bill can still be paid here)."""
        res = super().default_get(fields_list)
        if res.get("line_ids"):
            lines = self.env["account.move.line"].browse(res["line_ids"][0][2])
            free = lines - lines._api_in_progress()
            if not free:
                lines._api_check_not_in_progress()
            res["line_ids"] = [(6, 0, free.ids)]
        return res

    def _create_payments(self):
        self.line_ids._api_check_not_in_progress()
        return super()._create_payments()
