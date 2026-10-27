# Copyright 2026 Studio73 - Pablo Cortés <pablo.cortes@studio73.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import models

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class AccountBankingMandateCommon(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company_2 = cls.setup_other_company()["company"]
        cls._test_user.company_ids |= cls.company_2
        cls.partner_bank = cls._create_partner_bank(
            cls.partner,
            "FR66 1212 1212 1212 1212 1212 121",
            cls.company,
        )
        cls.mandate = (
            cls.env["account.banking.mandate"]
            .sudo()
            .create(
                {
                    "partner_bank_id": cls.partner_bank.id,
                    "signature_date": "2015-01-01",
                    "company_id": cls.company.id,
                }
            )
        )
        cls.alternative_bank_account = cls._create_partner_bank(
            cls.partner,
            "FR66 2222 2222 2222 2222 2222 222",
            cls.company,
        )
        cls.alternative_mandate = (
            cls.env["account.banking.mandate"]
            .sudo()
            .create(
                {
                    "partner_bank_id": cls.alternative_bank_account.id,
                    "signature_date": "2015-01-01",
                    "company_id": cls.company.id,
                }
            )
        )
        cls.other_company_bank_account = cls._create_partner_bank(
            cls.company_2.partner_id,
            "1234",
            cls.company_2,
        )
        cls.other_company_mandate = (
            cls.env["account.banking.mandate"]
            .sudo()
            .create(
                {
                    "partner_bank_id": cls.other_company_bank_account.id,
                    "signature_date": "2015-01-01",
                    "company_id": cls.company_2.id,
                }
            )
        )

    @classmethod
    def _create_partner_bank(
        cls,
        partner: models.Model,
        account_number: str,
        company: models.Model | None = None,
    ) -> models.Model:
        return cls.env["res.partner.bank"].create(
            {
                "account_number": account_number,
                "bank_name": "Test Bank",
                "bank_bic": "TESTBICXXXX",
                "partner_id": partner.id,
                "company_id": company.id if company else False,
            }
        )
