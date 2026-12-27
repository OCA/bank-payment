# Copyright 2026 KMEE
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.tools import format_amount


class AccountMove(models.Model):
    _inherit = "account.move"

    api_payment_info = fields.Char(
        string="Payment in Progress at the Bank",
        compute="_compute_api_payment_info",
        compute_sudo=True,
        help="Payment orders that are already paying this document through the "
        "bank API, with the status given by the bank.",
    )

    @api.depends("line_ids.payment_line_ids.api_in_progress")
    @api.depends_context("lang")
    def _compute_api_payment_info(self):
        labels = dict(
            self.env["account.payment.api.line"]
            ._fields["state"]
            ._description_selection(self.env)
        )
        for move in self:
            infos = []
            for payline in move.line_ids.payment_line_ids.filtered("api_in_progress"):
                sent = payline.api_line_ids.filtered(lambda x: x.state != "pending")
                infos.append(
                    _(
                        "%(order)s, %(amount)s, %(journal)s: %(status)s",
                        order=payline.order_id.name,
                        amount=format_amount(
                            self.env, payline.amount_currency, payline.currency_id
                        ),
                        journal=payline.order_id.journal_id.name or "",
                        status=labels[sent[-1:].state]
                        if sent
                        else _("Confirmed, not sent yet"),
                    )
                )
            move.api_payment_info = "; ".join(infos) or False

    @api.depends("line_ids.payment_line_ids.api_in_progress")
    def _compute_payment_state(self):
        """Show as in payment a bill whose open items are all being paid by the
        bank. It keeps its open balance: the payment is still a draft."""
        res = super()._compute_payment_state()
        for move in self:
            if (
                move.state != "posted"
                or not move.is_invoice(True)
                or move.payment_state not in ("not_paid", "partial")
            ):
                continue
            open_lines = move.line_ids.filtered(
                lambda x: x.display_type == "payment_term" and not x.reconciled
            )
            if open_lines and open_lines == open_lines._api_in_progress():
                move.payment_state = "in_payment"
        return res

    def button_draft(self):
        self.line_ids._api_check_not_in_progress()
        return super().button_draft()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        if cancel:
            self.line_ids._api_check_not_in_progress()
        return super()._reverse_moves(default_values_list, cancel=cancel)

    def js_assign_outstanding_line(self, line_id):
        self.line_ids._api_check_not_in_progress()
        return super().js_assign_outstanding_line(line_id)
