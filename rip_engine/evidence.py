"""Evidence step: turn evidence answers into the one rating per check the engine needs.

Each answer holds both the assessor's finding and the client's claim, plus an
evidence tag (data structure, Rule 5: "both kept, the tag decides which counts").
This module applies the tag rule. It is pure: plain dicts in, plain dicts out.

Tag rule (Vinay's confidence model proposal, section 1):
    Verified, Observed, Document-based -> assessor's finding
    Client-supplied                    -> client's claim
    Unverified                         -> the lower of finding and claim
    Missing                            -> blank (None); how blanks count is fix B5

Confidence (from tag weights) is not built yet: the weights are not decided.
"""
from collections import Counter

TAGS = (
    "Verified",
    "Observed",
    "Document-based",
    "Client-supplied",
    "Unverified",
    "Missing",
)
FINDING_TAGS = {"Verified", "Observed", "Document-based"}


def rating_for(item_id, answer):
    """Return the rating that counts for one answer, following the tag rule."""
    tag = answer.get("evidence_tag")
    finding = answer.get("assessor_finding")
    claim = answer.get("client_claim")

    if tag not in TAGS:
        raise ValueError(f"{item_id}: unknown evidence_tag {tag!r}; expected one of {TAGS}")
    if tag == "Missing":
        return None
    if tag in FINDING_TAGS:
        if finding is None:
            raise ValueError(f"{item_id}: {tag} needs an assessor_finding")
        return finding
    if tag == "Client-supplied":
        if claim is None:
            raise ValueError(f"{item_id}: Client-supplied needs a client_claim")
        return claim
    # Unverified: the lower of the two values that are present
    present = [v for v in (finding, claim) if v is not None]
    if not present:
        raise ValueError(f"{item_id}: Unverified needs an assessor_finding or client_claim")
    return min(present)


def ratings_from_answers(answers):
    """Return {item_id: rating or None} for every answer."""
    return {item_id: rating_for(item_id, a) for item_id, a in answers.items()}


def evidence_summary(answers):
    """Counts for the response: how many answers per tag, and how the rating was chosen."""
    tags = Counter(a["evidence_tag"] for a in answers.values())
    claims_used = sum(
        1
        for item_id, a in answers.items()
        if a["evidence_tag"] in ("Client-supplied", "Unverified")
        and a.get("client_claim") is not None
        and rating_for(item_id, a) == a["client_claim"]
        and a["client_claim"] != a.get("assessor_finding")
    )
    return {
        "tags": {t: tags.get(t, 0) for t in TAGS},
        "claims_used": claims_used,
        "missing": tags.get("Missing", 0),
    }
