# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import json


class DeliveryVerdict(gl.Contract):
    """Adjudicates a plain-language delivery dispute.

    A buyer and a seller each state their side in text. Validators run an
    LLM under the Equivalence Principle (prompt_comparative: the verdict
    field must match across validators) and the contract stores the
    ruling on-chain: refund, release, or split, with a one-line reason.
    """

    last_verdict: str
    last_reason: str
    cases_decided: u256

    def __init__(self):
        self.last_verdict = "none"
        self.last_reason = ""
        self.cases_decided = u256(0)

    @gl.public.write
    def judge(self, buyer_claim: str, seller_claim: str) -> None:
        prompt = f"""You are an impartial adjudicator for a small online sale.

Buyer says: {buyer_claim}
Seller says: {seller_claim}

Decide who the evidence favors. Choose exactly one verdict:
- "refund" if the buyer should get their money back
- "release" if the seller should keep the payment
- "split" if fault is genuinely shared

Respond using ONLY this JSON format, nothing else:
{{"verdict": str, "reason": str}}
The reason must be one short sentence."""

        def get_ruling():
            result = gl.nondet.exec_prompt(prompt)
            result = result.replace("```json", "").replace("```", "")
            return result

        result = gl.eq_principle.prompt_comparative(
            get_ruling, "The value of verdict has to match"
        )
        parsed = json.loads(result)
        verdict = parsed["verdict"]
        assert verdict in ("refund", "release", "split")
        self.last_verdict = verdict
        self.last_reason = str(parsed["reason"])[:280]
        self.cases_decided += u256(1)

    @gl.public.view
    def get_last_ruling(self) -> str:
        return self.last_verdict + " | " + self.last_reason

    @gl.public.view
    def get_cases_decided(self) -> u256:
        return self.cases_decided
