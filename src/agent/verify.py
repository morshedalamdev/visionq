"""Independent claim checks; never mutate the saved draft."""

from agent.contracts import Bundle, Draft


def verify(draft: Draft, bundle: Bundle) -> dict:
    facts = {x.reference: x.model_dump() for x in bundle.facts}
    passages = {x.reference: x for x in bundle.passages}
    numeric, documents, rejected = [], [], []
    seen = set()
    for claim in draft.numeric_claims:
        value = claim.model_dump()
        if facts.get(claim.reference) == value and claim.reference not in seen:
            numeric.append(value)
            seen.add(claim.reference)
        else:
            rejected.append(
                {"reference": claim.reference, "reason": "numeric_mismatch"}
            )
    for claim in draft.document_claims:
        passage = passages.get(claim.reference)
        if (
            passage
            and claim.excerpt.strip()
            and claim.excerpt in passage.text
            and claim.reference not in seen
        ):
            documents.append({**claim.model_dump(), "citation": passage.citation})
            seen.add(claim.reference)
        else:
            rejected.append(
                {"reference": claim.reference, "reason": "unsupported_excerpt"}
            )
    return {
        "numeric_claims": numeric,
        "document_claims": documents,
        "rejected": rejected,
    }


def finalize(
    original: dict, repair: dict | None = None, *, repair_failed=False
) -> dict:
    numeric = {x["reference"]: x for x in original["numeric_claims"]}
    documents = {x["reference"]: x for x in original["document_claims"]}
    if repair:
        for claim in repair["numeric_claims"]:
            numeric.setdefault(claim["reference"], claim)
        for claim in repair["document_claims"]:
            documents.setdefault(claim["reference"], claim)
    accepted = set(numeric) | set(documents)
    unresolved = [x for x in original["rejected"] if x["reference"] not in accepted]
    if repair:
        unresolved += [x for x in repair["rejected"] if x["reference"] not in accepted]
    status = (
        "abstained"
        if not accepted
        else ("partial" if unresolved or repair_failed else "answered")
    )
    return {
        "status": status,
        "numeric_claims": list(numeric.values()),
        "document_claims": list(documents.values()),
        "unresolved": unresolved,
        "repair_failed": repair_failed,
        "verification_status": "numeric checks passed; document support cited"
        if accepted
        else "no substantive supported answer",
    }
