# ADR-0012: Mortgage bonus as products with points, caps and a held selection

Status: accepted

Context: the Loans page modelled the bonus as one "required products" cost against one rate difference. Real contracts give points per product (with conditions such as a minimum premium or balance), cap them per group and in total, and recheck once a year. The author wants to see what each choice of products costs.

Decision:
- Store the contract's terms and a list of products per loan in the app database (migration 0009); nothing from the contract is hard-coded or committed.
- Points add up per group, each group is capped, then the total. Eligibility is checked today (a premium above its minimum; a linked account at least its minimum balance).
- From the first bonified payment the payment is recalculated so the end date stays, as the contract describes. A product dropped may still cost something ("if dropped"), so legally required cover bought elsewhere is counted.
- Each choice is held to the end of the loan, priced as interest + product costs, and compared with keeping everything, the minimum and the cheapest combination (exhaustive search, at most 12 optional products, ties keep more products).

Update (migration 0010): premiums can follow a schedule by policy year (a term life price table rises steeply with age, so a flat premium understated its cost several times over), and products can share a tiered bundle discount on their combined yearly premiums. Costs are therefore computed month by month per combination; a combination's cost is no longer the sum of its products' costs, which is why each product's value is measured by removing it from the whole selection.

Consequences: results answer "which set of products is cheapest under the premiums entered", not what the cover is worth; the yearly recheck (dropping a product next year) is approximated by trying each choice; the Loans page's single-cost break-even remains for loans without bonus terms.
