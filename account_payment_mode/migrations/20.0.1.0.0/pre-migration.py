from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.set_xml_ids_noupdate_value(
        "account_payment_mode", ["view_account_invoice_report_search"], False
    )
