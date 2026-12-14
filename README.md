# DeliveryVerdict — GenLayer Intelligent Contract

An original Intelligent Contract that adjudicates a plain-language delivery
dispute between a buyer and a seller.

- Both sides state their claim in text.
- Validators run an LLM under the Equivalence Principle
  (`gl.eq_principle.prompt_comparative`, the `verdict` field must match
  across validators).
- The ruling — `refund`, `release`, or `split`, with a one-line reason —
  is stored on-chain, together with a counter of decided cases.

## Contract

`contracts/delivery_verdict.py`

- `judge(buyer_claim: str, seller_claim: str)` — write method, runs the
  adjudication and stores the ruling.
- `get_last_ruling() -> str` — view, returns `"<verdict> | <reason>"`.
- `get_cases_decided() -> u256` — view, number of decided cases.

## Deploy (GenLayer Studio network)

Deployed from the Portal agent wallet
`0xb09705eCeB78C1059648e337fffb072ea6163E17` with genlayer-js
(`deployContract`, fee estimate via `estimateTransactionFees`).

Deployment details are recorded in the GenLayer Portal builder
contribution submission.
