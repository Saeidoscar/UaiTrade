from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4


PROPOSALS: dict[str, dict] = {}


def create_proposal(payload: dict) -> dict:
    proposal_id = uuid4().hex[:12]
    now = datetime.now(timezone.utc)
    proposal = {
        "id": proposal_id,
        "status": "pending_user_confirmation",
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=15)).isoformat(),
        "confirmation_phrase": f"CONFIRM PAPER TRADE {proposal_id}",
        **payload,
    }
    PROPOSALS[proposal_id] = proposal
    return proposal


def confirm_proposal(proposal_id: str, phrase: str) -> dict:
    proposal = PROPOSALS.get(proposal_id)
    if not proposal:
        raise KeyError("Unknown trade proposal.")
    if proposal["status"] != "pending_user_confirmation":
        raise ValueError("This proposal is no longer pending confirmation.")
    expires_at = datetime.fromisoformat(proposal["expires_at"])
    if datetime.now(timezone.utc) >= expires_at:
        proposal["status"] = "expired"
        raise ValueError("This trade proposal has expired.")
    if phrase != proposal["confirmation_phrase"]:
        raise ValueError("Confirmation phrase does not match this proposal.")
    proposal["status"] = "confirmed_for_paper_only"
    proposal["confirmed_at"] = datetime.now(timezone.utc).isoformat()
    return proposal
