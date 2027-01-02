# Copyright 2019 Tecnativa - Carlos Dauden
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    contact_mandate_id = fields.Many2one(
        comodel_name="account.banking.mandate",
        company_dependent=True,
    )

    @api.depends_context("company")
    def _compute_valid_mandate_id(self):
        partners = self.with_company(self.env.company)
        partners_to_process = partners.filtered(
            lambda x: x.contact_mandate_id.state == "valid"
        )
        for partner in partners_to_process:
            partner.valid_mandate_id = partner.contact_mandate_id
        return super(
            ResPartner, partners - partners_to_process
        )._compute_valid_mandate_id()
