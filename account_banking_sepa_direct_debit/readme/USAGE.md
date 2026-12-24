In the menu *Invoicing/Accounting \> Customers \> Debit Order*, create a
new debit order and select the Payment Mode dedicated to SEPA Direct
Debit that you created during the configuration step.

The SEPA rules don't allow a file with direct debits of both schemes, Basic (CORE) and
Enterprise (B2B), and many banks reject it, so an order mixing mandates of both schemes
shows a warning with the lines of each scheme. It doesn't block the order, as a bank may
accept such files under its agreement with the creditor. When adding journal items to
the order, the *SEPA Scheme* filter proposes only the ones to be debited with a mandate
of that scheme.
