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

## Deployment (14 Dec 2026)

- Network: GenLayer Studio (chain 61999)
- Contract: `0x5A74ea5E0b20B1F8F5CF4db69C908433e93b3bE3`
- Deploy tx: `0xff1c3dd67cca5a2223701cd83112976715b6470ed8d409e5a580bacc5d3c3104`
- First `judge()` tx: `0xd7e4c0fd735ea78618d7e15732d909f54c61999619d72b149a8097a6a1c70ecc`
  — verdict `release`, cases decided 1 (read back via `get_last_ruling()`).
