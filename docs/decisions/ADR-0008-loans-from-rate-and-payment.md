# ADR-0008: Loans are projected from rate and payment, not from the Bluecoins schedule

Status: accepted

Context: Bluecoins' recurring reminders freeze the first payment's principal/interest split and generate a limited number of occurrences. On the author's mortgage the schedule repeats one split for 196 months and stops in 2043, leaving most of the debt unpaid and wrongly showing no amortization.

Decision: the app amortizes each loan itself (constant payment, interest = balance x rate / 12 rounded to cents per month). The rate is inferred from the interest recorded with the last real payment unless the user enters one; the payment comes from the user, the first scheduled payment or the last real payment. The Bluecoins schedule is only used for the first payment date and to warn when it disagrees. Loans without payments (a new loan) take their terms from the app database.

Consequences: results match recorded payments to the cent and do not depend on how many reminders Bluecoins generated; a variable-rate loan needs its terms updated by hand.

Update (M7): a loan that has not been charged yet takes its rate and its maturity date from the app and gets an estimated payment (flagged as such) until a real payment is recorded. Terms stay in the app database rather than in Bluecoins account descriptions, which the backup does not expose.
