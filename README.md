# DeliveryVerdict — Intelligent Contract for delivery dispute adjudication (v2)

An original GenLayer Intelligent Contract that adjudicates delivery disputes
between a buyer and a seller with a **full case lifecycle**, written
adjudication rules, per-case rulings and a one-shot appeal. Validators run an
LLM under the Equivalence Principle (`gl.eq_principle.prompt_comparative`, the
verdict field must match across validators).

v2 answers the steward feedback on v1 ("no case lifecycle or further
adjudication rules"): v1 was a single `judge(buyer_claim, seller_claim)` call
storing only the latest ruling. v2 replaces that with stateful cases.

## Lifecycle

```
OPEN -> EVIDENCE -> READY -> RULED -> (APPEALED -> FINAL)
```

- `open_case(buyer, seller, order_ref, amount, evidence_window_seconds)` —
  only a party may open; validates addresses, buyer != seller, positive
  amount, evidence window 60s..30d. Status `OPEN`, deadline recorded.
- `submit_evidence(case_id, evidence)` — each party writes only its own side,
  once, before the deadline. First submission: `EVIDENCE`; both in: `READY`.
- `judge(case_id)` — party-only; rejected unless both evidence submissions are
  in **or** the evidence deadline has passed (with at least one side on
  record). Stores verdict + reason **per case**, status `RULED`.
- `appeal(case_id, new_evidence)` — either party, once per case, only from
  `RULED`. Status `APPEALED`.
- `judge(case_id)` again — appeal ruling under the same rules; the first
  ruling is overturned only if the new evidence materially changes the
  balance. Status `FINAL`, final verdict + reason stored per case.
- Getters: `get_case(case_id)` (full case record as JSON),
  `get_case_count()`, `get_cases_decided()`.

Every transition validates the caller (`gl.message.sender_address`) and the
current status; illegal transitions (judging early, evidence after the
deadline, double evidence, second appeal, non-party calls) are rejected.

## Adjudication rules (written into the validator prompt)

1. Burden of proof: seller proves shipment + delivery to the order address;
   buyer proves payment + non-receipt/wrong delivery.
2. Tracking/delivery matching the buyer's order address and city -> `release`,
   unless the buyer proves the item was wrong or damaged.
3. No credible proof of shipment, or delivery to a different address/city
   than the order -> `refund`.
4. A party that submitted no evidence by the deadline loses, unless the other
   side's own evidence contradicts its claim.
5. Genuinely shared fault (late but received, partial damage, both sides
   partly unresponsive) -> `split`.
6. Only verifiable facts in the evidence are weighed.

## Deployment (GenLayer Studio, chain 61999)

- Contract v2: `0xe732042D02779afDd109878EFC3260Be73015b21`
- Deploy tx: `0xe8389cfb25cf1669274cd9b78bd1f0db18a926c65acd307a2a8a6bd81945f404`
- Explorer: https://explorer-studio.genlayer.com/address/0xe732042D02779afDd109878EFC3260Be73015b21

## End-to-end proof (case 0, exercised on Studio)

| Step | Tx | Result read back on-chain |
|---|---|---|
| `open_case` (ORDER-2026-001, amount 1500000, 1h window) | `0x07a75aa11eea104b6d15b4295d0ad8acd00797b83deedcd10c6d8cbe2b1843ad` | status `OPEN`, deadline recorded |
| buyer `submit_evidence` (delivered to wrong city) | `0xaa4ed4c3aa6daa000b10712438b8c1e3258868aced546c303c9abccb52bfdec1` | status `EVIDENCE` |
| seller `submit_evidence` (carrier marked delivered, Surabaya) | `0x38622481189dad1dfe07da291349a5634446d981eea31032fdbde90c55420464` | status `READY` |
| `judge` | `0xf8528f73af0627bd71b51cc426465c860ba95a772dd83ea8ddd0c5e448950611` | `RULED`, verdict `refund` — "Under rule 3, the verdict is refund because delivery went to a different city than the buyer's order address." |
| seller `appeal` (carrier GPS/photo: handed to buyer at Bandung order address; Surabaya was a sorting-hub scan) | `0xd24051760e0b20d8d5e8a7d42f3475f07eef3270a61e2bd1370bb60e1571d20e` | status `APPEALED` |
| `judge` (appeal) | `0x1090b455d29188320c6727c82a52fb95d14c59684f021ec1dc8f53615a127bee` | `FINAL`, final verdict `release` — "New GPS/photo evidence proves delivery to Bandung order address under rule 2." |

`get_cases_decided()` = 1. The full case record (parties, evidence, both
rulings, appeal) is readable via `get_case(0)`.

## v1 (superseded)

Contract `0x5A74ea5E0b20B1F8F5CF4db69C908433e93b3bE3`, deploy tx
`0xff1c3dd67cca5a2223701cd83112976715b6470ed8d409e5a580bacc5d3c3104`.
Kept on-chain for reference; v2 above is the current version.
