This module adds several options on Payment Modes, cf
Invoicing/Accounting \> Configuration \> Management \> Payment Modes.

With the option *Apply Early Payment Discounts* on a payment mode, the
early payment discounts of the payment terms are taken into account in
the payment orders of this payment mode:

- the wizard to select the move lines also proposes the journal items
  whose discount date is in the selected period, as long as the discount
  can still be obtained;
- when the payment execution date type is *Due Date*, the journal items
  are scheduled on their discount date instead of their due date;
- on confirmation, the discount is deducted from the amount of the
  transactions paid until the discount date, and it is booked on the
  journal entries of the payments, as when registering a payment.
