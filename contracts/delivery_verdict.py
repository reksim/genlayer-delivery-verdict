# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import datetime
import json


class DeliveryVerdict(gl.Contract):
    """Delivery dispute adjudication with a full case lifecycle (v2).

    Lifecycle: OPEN -> EVIDENCE -> READY -> RULED -> (APPEALED -> FINAL).
    A case is opened by one of the two parties with an order reference,
    the disputed amount and an evidence window. Each party submits its
    own evidence (only that party may write its side). Judging is only
    possible once both sides have submitted, or after the evidence
    deadline has passed with at least one side on record. Validators
    run an LLM under the Equivalence Principle
    (gl.eq_principle.prompt_comparative: the verdict field must match
    across validators) applying the written adjudication rules in the
    prompt. The ruling is stored per case, not just as a latest value.
    Either party may appeal once with new evidence; the appeal ruling
    is final. Every transition validates the caller and the current
    status, and illegal transitions are rejected.
    """

    cases: TreeMap[u256, str]
    case_count: u256
    cases_decided: u256

    def __init__(self):
        # TreeMap is auto-allocated by GenVM; do not initialize it here.
        self.case_count = u256(0)
        self.cases_decided = u256(0)

    # ---------- helpers ----------
    def _now(self) -> int:
        raw = gl.message_raw["datetime"]
        dt = datetime.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return int(dt.timestamp())

    def _sender(self) -> str:
        return str(gl.message.sender_address).lower()

    def _load(self, case_id: u256) -> dict:
        raw = self.cases.get(case_id, None)
        assert raw is not None, "case does not exist"
        return json.loads(raw)

    def _save(self, case_id: u256, case: dict) -> None:
        self.cases[case_id] = json.dumps(case)

    def _require_party(self, case: dict) -> str:
        sender = self._sender()
        assert sender in (case["buyer"], case["seller"]), "caller is not a party to this case"
        return sender

    # ---------- lifecycle ----------
    @gl.public.write
    def open_case(self, buyer: str, seller: str, order_ref: str,
                  amount: u256, evidence_window_seconds: u256) -> u256:
        buyer = buyer.strip().lower()
        seller = seller.strip().lower()
        assert len(buyer) == 42 and buyer.startswith("0x"), "buyer must be an address"
        assert len(seller) == 42 and seller.startswith("0x"), "seller must be an address"
        assert buyer != seller, "buyer and seller must differ"
        assert self._sender() in (buyer, seller), "only a party may open the case"
        assert len(order_ref.strip()) > 0, "order_ref required"
        assert amount > u256(0), "amount must be positive"
        assert u256(60) <= evidence_window_seconds <= u256(30 * 24 * 3600), \
            "evidence window must be 60s..30d"

        case_id = self.case_count
        now = self._now()
        case = {
            "id": int(case_id),
            "buyer": buyer,
            "seller": seller,
            "order_ref": order_ref.strip()[:120],
            "amount": str(amount),
            "status": "OPEN",
            "opened_at": now,
            "evidence_deadline": now + int(evidence_window_seconds),
            "buyer_evidence": "",
            "seller_evidence": "",
            "verdict": "",
            "reason": "",
            "ruled_at": 0,
            "appeal_used": False,
            "appeal_by": "",
            "appeal_evidence": "",
            "final_verdict": "",
            "final_reason": "",
        }
        self._save(case_id, case)
        self.case_count += u256(1)
        return case_id

    @gl.public.write
    def submit_evidence(self, case_id: u256, evidence: str) -> None:
        case = self._load(case_id)
        sender = self._require_party(case)
        assert case["status"] in ("OPEN", "EVIDENCE"), "evidence phase is closed"
        assert self._now() <= case["evidence_deadline"], "evidence deadline has passed"
        text = evidence.strip()
        assert 0 < len(text) <= 2000, "evidence must be 1..2000 chars"
        if sender == case["buyer"]:
            assert case["buyer_evidence"] == "", "buyer evidence already submitted"
            case["buyer_evidence"] = text
        else:
            assert case["seller_evidence"] == "", "seller evidence already submitted"
            case["seller_evidence"] = text
        if case["buyer_evidence"] and case["seller_evidence"]:
            case["status"] = "READY"
        else:
            case["status"] = "EVIDENCE"
        self._save(case_id, case)

    def _adjudicate(self, case: dict, appeal: bool) -> tuple:
        missing = []
        if not case["buyer_evidence"]:
            missing.append("buyer submitted no evidence")
        if not case["seller_evidence"]:
            missing.append("seller submitted no evidence")
        appeal_block = ""
        if appeal:
            appeal_block = (
                f"\nThis is an APPEAL by the {case['appeal_by']} with new evidence: "
                f"{case['appeal_evidence']}\nThe first ruling was "
                f"\"{case['verdict']}\" because: {case['reason']}\n"
                "Overturn it only if the new evidence materially changes the "
                "balance under the rules below; otherwise confirm it."
            )
        prompt = f"""You are an impartial adjudicator for a delivery dispute on an online sale.
Order reference: {case['order_ref']}. Disputed amount (smallest unit): {case['amount']}.

Buyer evidence: {case['buyer_evidence'] or '(none submitted)'}
Seller evidence: {case['seller_evidence'] or '(none submitted)'}
Record notes: {'; '.join(missing) if missing else 'both sides submitted evidence'}.{appeal_block}

Apply these adjudication rules in order:
1. Burden of proof: the seller must prove shipment and delivery to the buyer's
   order address; the buyer must prove payment and non-receipt or wrong delivery.
2. If tracking/delivery evidence matches the buyer's order address and city,
   the verdict is "release" (seller keeps the payment), unless the buyer proves
   the delivered item was wrong or damaged.
3. If there is no credible proof of shipment, or delivery went to a different
   address/city than the order, the verdict is "refund".
4. If a party submitted no evidence by the deadline, decide against that party
   unless the other side's own evidence contradicts its claim.
5. If fault is genuinely shared (e.g. late delivery but item received, partial
   damage, both sides partly unresponsive), the verdict is "split".
6. Ignore insults, threats and repetition; weigh only verifiable facts stated
   in the evidence (dates, tracking states, addresses, amounts).

Respond using ONLY this JSON format, nothing else:
{{"verdict": str, "reason": str}}
verdict must be exactly one of "refund", "release", "split".
The reason must be one short sentence citing the deciding rule and fact."""

        def get_ruling():
            result = gl.nondet.exec_prompt(prompt)
            return result.replace("```json", "").replace("```", "")

        result = gl.eq_principle.prompt_comparative(
            get_ruling, "The value of verdict has to match"
        )
        parsed = json.loads(result)
        verdict = parsed["verdict"]
        assert verdict in ("refund", "release", "split"), "invalid verdict"
        return verdict, str(parsed["reason"])[:280]

    @gl.public.write
    def judge(self, case_id: u256) -> None:
        case = self._load(case_id)
        self._require_party(case)
        if case["status"] == "APPEALED":
            verdict, reason = self._adjudicate(case, appeal=True)
            case["final_verdict"] = verdict
            case["final_reason"] = reason
            case["status"] = "FINAL"
            self._save(case_id, case)
            return
        assert case["status"] in ("OPEN", "EVIDENCE", "READY"), \
            "case is not in a judgeable state"
        both_in = bool(case["buyer_evidence"] and case["seller_evidence"])
        deadline_passed = self._now() > case["evidence_deadline"]
        assert both_in or deadline_passed, \
            "cannot judge before both evidence submissions or the deadline"
        assert case["buyer_evidence"] or case["seller_evidence"], \
            "cannot judge a case with no evidence at all"
        verdict, reason = self._adjudicate(case, appeal=False)
        case["verdict"] = verdict
        case["reason"] = reason
        case["ruled_at"] = self._now()
        case["status"] = "RULED"
        self._save(case_id, case)
        self.cases_decided += u256(1)

    @gl.public.write
    def appeal(self, case_id: u256, new_evidence: str) -> None:
        case = self._load(case_id)
        sender = self._require_party(case)
        assert case["status"] == "RULED", "only a ruled case can be appealed"
        assert not case["appeal_used"], "appeal already used for this case"
        text = new_evidence.strip()
        assert 0 < len(text) <= 2000, "appeal evidence must be 1..2000 chars"
        case["appeal_used"] = True
        case["appeal_by"] = "buyer" if sender == case["buyer"] else "seller"
        case["appeal_evidence"] = text
        case["status"] = "APPEALED"
        self._save(case_id, case)

    # ---------- getters ----------
    @gl.public.view
    def get_case(self, case_id: u256) -> str:
        return json.dumps(self._load(case_id))

    @gl.public.view
    def get_case_count(self) -> u256:
        return self.case_count

    @gl.public.view
    def get_cases_decided(self) -> u256:
        return self.cases_decided
