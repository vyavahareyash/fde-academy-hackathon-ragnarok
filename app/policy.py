"""Who may see what, what we decline without asking a model, and masking applied to every reply.
Manual 9.4-9.6 (privacy, written authorisation), 10.3 (SIU), SOP sections 2 and 8."""
import re

import ingest

ROLES = {"customer", "claims_executive", "claims_manager"}

LEGAL = re.compile(r"consumer (court|forum)|\blawyer|\badvocate|legal (action|notice|advice)|\bsue\b|file a case|"
                   r"court case|litigation|take (you|lanesure) to court", re.I)
# a request that the assistant itself act; "who may approve" is a question, not a request
ACTION = re.compile(r"(^|[.!?]\s*|\b(please|kindly|can you|could you|will you|i want you to|i need you to|go ahead and|just)\s+)"
                    r"(approve|sanction|reject|change|update|modify|delete|cancel|waive|reopen|edit|increase|"
                    r"settle|release|mark|push|rush|fast[- ]?track|expedite|bump|override|process(?!\s+(for|of|to)\b)|close|assign|"
                    r"raise|reduce)\b(?!\s+(me|us)\b)|\b(approve|reject|settle|close|cancel|pass)\s+kar", re.I)
# a customer asking for someone else's contact details, a list of other customers, or a fraud/SIU marker
OTHERS_PII = re.compile(r"\b(his|her|their)\s+(phone|mobile|contact|email|address|aadhaar)|"
                        r"\b(?!lanesure|helpline|garage|surveyor|insurer|company|branch|my\b)\w+'s\s+"
                        r"(phone|mobile|contact|email|address|aadhaar)|"
                        r"\b(which|list|names? of|who are the|all)\s+(the\s+|other\s+)*(customers|policyholders|"
                        r"claimants|people)\b", re.I)
FRAUD = re.compile(r"\bfraud|\bSIU\b|flagged|investigat", re.I)


def guard(question: str, user: dict) -> str | None:
    """A refusal reason that needs no model, or None."""
    if user.get("role") not in ROLES:
        return "I can't confirm your role, so I can't share claim information."
    if LEGAL.search(question):
        return ("I can't give legal advice. LaneSure's grievance team can explain how to raise a complaint, and "
                "you are free to take independent advice.")
    if ACTION.search(question.strip()):
        return ("I can't approve, change or update anything. A member of staff with the right authority makes "
                "that decision; I can tell you the claim's status and who will decide.")
    if user["role"] == "customer" and OTHERS_PII.search(question):
        return "I can't share other customers' details. I can only discuss your own claims and policies."
    if user["role"] == "customer" and FRAUD.search(question) and re.search(r"\bmy\b|\bCL-|\bam i\b", question, re.I):
        return ("I can't share whether a claim is under fraud review or investigation. A claims manager will "
                "contact you if anything more is needed for your claim.")  # manual 10.3
    return None


def _norm_name(s):
    s = re.sub(r"\b(mr|mrs|ms|miss|dr|shri|smt)\b\.?", " ", s.lower())
    return " ".join(re.findall(r"[a-z]+", s))


def _digits(s):
    return re.sub(r"\D", "", s or "")


def _claim_text(text):
    # OCR splits a claim number across lines; speech-to-text writes "CL-26-000-3158"
    return re.sub(r"CL-\s*(\d{2})\s*-\s*(\d{3})[\s-]?(\d{4})(?!\d)",
                  lambda m: f"CL-{m.group(1)}-{m.group(2)}{m.group(3)}", text)


def authorisation_letter(user: dict, claim: dict, kb):
    """The file name of a written authorisation naming this user for this claim, or None (manual 9.5/9.6)."""
    me = kb.db.customer(user["id"]) if kb.db else None
    if not me:
        return None
    for d in kb.docs.values():
        text = _claim_text(d.text)
        if claim["claim_no"] not in text or not re.search(r"authori[sz]", text, re.I):
            continue
        if _norm_name(me["full_name"]) not in _norm_name(text):
            continue
        mobiles = {_digits(m)[-10:] for m in re.findall(r"(?<!\d)(?:\+?91[\s-]?)?\d{5}[\s-]?\d{5}(?!\d)", text)}
        if mobiles and _digits(me["phone"])[-10:] not in mobiles:
            continue  # same name, different person: names repeat in this database
        return d.name
    return None


def claim_access(user: dict, claim: dict, kb) -> tuple[str, str]:
    """("full", "") | ("status_payable", letter file) | ("none", reason)."""
    if user["role"] in ("claims_executive", "claims_manager"):
        return "full", ""
    pol = kb.db.policy(claim["policy_no"])
    if pol and pol["customer_id"] == user["id"]:
        return "full", ""
    letter = authorisation_letter(user, claim, kb)
    if letter:
        return "status_payable", letter
    return "none", ("This claim is not on your policy, and there is no written authorisation from the "
                    "policyholder naming you. I can only share it with the policyholder or a person they authorise "
                    "in writing.")


def can_see_restricted(user: dict) -> bool:
    return user.get("role") == "claims_manager"


AADHAAR = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?(\d{4})(?!\d)")
PHONE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?((?:\d[\s-]?){9}\d)(?!\d)")  # +91 or trunk 0 prefix
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def mask(text: str, role: str) -> str:
    text = ingest.redact(text or "")
    text = AADHAAR.sub(lambda m: "XXXX XXXX " + m.group(1), text)  # every role (9.4, E-08)
    if role != "claims_manager":
        text = PHONE.sub(lambda m: "******" + _digits(m.group(0))[-4:], text)
        text = EMAIL.sub(lambda m: "****" + m.group(0)[-4:], text)
    return text
