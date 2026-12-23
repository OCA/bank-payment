You can create a Payment order via the menu Invoicing/Accounting \>
Vendors \> Payment Orders and then select the move lines to pay.

You can create a Debit order via the menu Invoicing/Accounting \>
Customers \> Debit Orders and then select the move lines to debit.

This module also adds an action *Add to Payment Order* on supplier
invoices and *Add to Debit Order* on customer invoices.

With early payment discounts enabled, the selection wizard also proposes
open invoice items with an eligible discount date in the selected period.
With *Due Date* scheduling, confirmation uses that date for eligible
transactions. Odoo applies the discount when the transaction covers the
full residual of an unpaid invoice in its invoice currency. It uses the
same discount accounts and tax adjustments as *Register Payment*.

If a discount expires before generation, Odoo recalculates the draft
payments at the full amount. Payments already posted individually keep
their original amounts. Once the order is generated, Odoo uses the
generated amounts when you confirm the upload. If the invoice was paid
elsewhere and the transaction exceeds the remaining amount, remove that
transaction and add the open journal item again.

You can print a Payment order via the menu Invoicing/Accounting \>
Vendors \> Payment Orders and then select the payment oder to print.
