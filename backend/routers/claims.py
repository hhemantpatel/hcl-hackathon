"""Claims: raise a claim, my claims, claim tracker, document upload (owner: Harshita).
PS SS-G1 to SS-G3, scenario 12.

Every query joins policies and checks "customer_id = %s": a customer only sees their own claims;
anyone else's claim number gives 404, the same as a number that does not exist (scenario 3).
Dates use DEMO_TODAY (26 Nov 2026), like every other date rule, so the tracker matches the PS.
"""
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend.config import DEMO_TODAY
from backend.db import connect
from backend.security import get_current_user

router = APIRouter(prefix="/api/claims", tags=["claims"])

# The four documents (SS-G3). The first three are needed before a decision; the discharge
# summary follows after discharge (PS claims procedure document).
DOCUMENTS = {
    "ID_CARD": "Health card or ID card",
    "DOCTOR_ADVICE": "Doctor's advice",
    "COST_ESTIMATE": "Cost estimate from the hospital",
    "DISCHARGE_SUMMARY": "Discharge summary (after discharge)",
}
NEEDED_BEFORE_DECISION = ["ID_CARD", "DOCTOR_ADVICE", "COST_ESTIMATE"]
DECISION_WORKING_DAYS = 3                    # PS: a decision within 3 working days of a complete file
ALLOWED_FILES = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
MAX_FILE_BYTES = 5 * 1024 * 1024             # 5 MB
UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "claims"  # not pushed (.gitignore)


class ClaimRequest(BaseModel):
    policyId: int
    memberId: int
    hospital: str = Field(min_length=3, max_length=200)
    admissionDate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")   # YYYY-MM-DD
    mode: str = Field(pattern=r"^(CASHLESS|REIMBURSEMENT)$")
    estimate: Decimal = Field(gt=0, le=10000000, decimal_places=2)


@router.get("/policies")
async def policies_for_a_claim(user=Depends(get_current_user)):
    # The claim form's choices: my policies in force today, each with its insured members.
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT p.id, p.policy_no, p.start_date, p.end_date, pl.name AS plan"
            " FROM policies p JOIN plans pl ON pl.id = p.plan_id"
            " WHERE p.customer_id = %s AND p.status = 'ACTIVE' AND p.start_date <= %s AND p.end_date >= %s"
            " ORDER BY p.start_date",
            (user["id"], DEMO_TODAY, DEMO_TODAY),
        )
        policies = await cur.fetchall()
        result = []
        for p in policies:
            cur = await conn.execute(
                "SELECT id, name FROM policy_members WHERE policy_id = %s ORDER BY id", (p["id"],))
            members = await cur.fetchall()
            result.append({"id": p["id"], "policyNo": p["policy_no"], "plan": p["plan"],
                           "startDate": p["start_date"], "endDate": p["end_date"], "members": members})
    return result


@router.post("", status_code=201)
async def raise_claim(body: ClaimRequest, user=Depends(get_current_user)):
    admission = parse_date(body.admissionDate)
    async with await connect() as conn:   # one transaction: claim + its 4 document rows
        cur = await conn.execute(
            # FOR UPDATE: a free-look cancel of this policy waits until the claim is saved (and then
            # sees it), so a claim can never land on a policy that was just cancelled and refunded.
            "SELECT id, status, start_date, end_date FROM policies WHERE id = %s AND customer_id = %s"
            " FOR UPDATE",
            (body.policyId, user["id"]),
        )
        policy = await cur.fetchone()
        if policy is None:
            raise HTTPException(404, "Policy not found")
        if policy["status"] != "ACTIVE":
            raise HTTPException(409, "This policy is cancelled, so a claim cannot be raised")
        # SS-G1: a claim only on a policy that was in force on the admission date.
        if not policy["start_date"] <= admission <= policy["end_date"]:
            raise HTTPException(409, "The policy was not in force on the admission date "
                                     f"({policy['start_date']} to {policy['end_date']})")
        cur = await conn.execute(
            "SELECT id FROM policy_members WHERE id = %s AND policy_id = %s", (body.memberId, policy["id"]))
        if await cur.fetchone() is None:
            raise HTTPException(404, "This person is not insured on this policy")

        cur = await conn.execute("SELECT nextval('claim_numbers') AS n")
        number = (await cur.fetchone())["n"]
        claim_no = f"CL-{DEMO_TODAY:%y}-{number:04d}"         # CL-26-0390
        cur = await conn.execute(
            "INSERT INTO claims (claim_no, policy_id, member_id, hospital, admission_date, mode,"
            " estimate, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (claim_no, policy["id"], body.memberId, body.hospital.strip(), admission, body.mode,
             body.estimate, DEMO_TODAY),
        )
        claim_id = (await cur.fetchone())["id"]
        for doc_type in DOCUMENTS:   # every document starts as DUE
            await conn.execute(
                "INSERT INTO claim_documents (claim_id, doc_type, status, updated_at)"
                " VALUES (%s, %s, 'DUE', %s)", (claim_id, doc_type, DEMO_TODAY))
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, 'CLAIM_RAISED', 'claim', %s, %s)", (user["id"], claim_id, claim_no))
    return await claim_detail(claim_no, user)


@router.get("")
async def my_claims(user=Depends(get_current_user)):
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT c.claim_no, c.hospital, c.admission_date, c.mode, c.estimate, c.status,"
            " p.policy_no, m.name AS member"
            " FROM claims c JOIN policies p ON p.id = c.policy_id"
            " JOIN policy_members m ON m.id = c.member_id"
            " WHERE p.customer_id = %s ORDER BY c.created_at DESC, c.id DESC",
            (user["id"],),
        )
        rows = await cur.fetchall()
    return [{"claimNo": r["claim_no"], "policyNo": r["policy_no"], "member": r["member"],
             "hospital": r["hospital"], "admissionDate": r["admission_date"], "mode": r["mode"],
             "estimate": str(r["estimate"]), "status": r["status"]} for r in rows]


@router.get("/{claim_no}")
async def claim_detail(claim_no: str, user=Depends(get_current_user)):
    async with await connect() as conn:
        claim = await find_my_claim(conn, claim_no, user)
        cur = await conn.execute(
            "SELECT doc_type, status, updated_at FROM claim_documents WHERE claim_id = %s", (claim["id"],))
        documents = {d["doc_type"]: d for d in await cur.fetchall()}

    doc_list = []
    for doc_type, label in DOCUMENTS.items():
        doc = documents.get(doc_type)
        received = doc is not None and doc["status"] == "RECEIVED"
        doc_list.append({"type": doc_type, "label": label, "status": "RECEIVED" if received else "DUE",
                         "date": doc["updated_at"].date() if received else None})
    return {"claimNo": claim["claim_no"], "policyNo": claim["policy_no"], "plan": claim["plan"],
            "member": claim["member"], "hospital": claim["hospital"],
            "admissionDate": claim["admission_date"], "mode": claim["mode"],
            "estimate": str(claim["estimate"]), "status": claim["status"],
            "steps": tracker_steps(claim, doc_list), "documents": doc_list}


@router.post("/{claim_no}/documents/{doc_type}")
async def upload_document(claim_no: str, doc_type: str, file: UploadFile, user=Depends(get_current_user)):
    if doc_type not in DOCUMENTS:
        raise HTTPException(404, "Unknown document type")
    extension = ALLOWED_FILES.get(file.content_type or "")
    if extension is None:
        raise HTTPException(422, "Upload a PDF, JPG or PNG file")
    content = await file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(422, "The file is larger than 5 MB")
    if not content:
        raise HTTPException(422, "The file is empty")

    async with await connect() as conn:
        # lock=True: two uploads for the same claim run one after the other, so the last one
        # always sees every document and moves the claim to DOCUMENTS_COMPLETE.
        claim = await find_my_claim(conn, claim_no, user, lock=True)
        # The file name is made by us, never taken from the upload, so it cannot point elsewhere.
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        (UPLOAD_DIR / f"{claim['id']}_{doc_type}.{extension}").write_bytes(content)
        await conn.execute(
            "UPDATE claim_documents SET status = 'RECEIVED', updated_at = %s"
            " WHERE claim_id = %s AND doc_type = %s", (DEMO_TODAY, claim["id"], doc_type))
        # All documents needed before a decision are in: the tracker moves on.
        cur = await conn.execute(
            "SELECT COUNT(*) AS due FROM claim_documents WHERE claim_id = %s AND status = 'DUE'"
            " AND doc_type = ANY(%s)", (claim["id"], NEEDED_BEFORE_DECISION))
        if (await cur.fetchone())["due"] == 0 and claim["status"] == "INTIMATED":
            await conn.execute("UPDATE claims SET status = 'DOCUMENTS_COMPLETE' WHERE id = %s", (claim["id"],))
    return await claim_detail(claim_no, user)


async def find_my_claim(conn, claim_no, user, lock=False):
    cur = await conn.execute(
        "SELECT c.*, p.policy_no, pl.name AS plan, m.name AS member"
        " FROM claims c JOIN policies p ON p.id = c.policy_id JOIN plans pl ON pl.id = p.plan_id"
        " JOIN policy_members m ON m.id = c.member_id"
        " WHERE c.claim_no = %s AND p.customer_id = %s" + (" FOR UPDATE OF c" if lock else ""),
        (claim_no, user["id"]),
    )
    claim = await cur.fetchone()
    if claim is None:
        raise HTTPException(404, "Claim not found")
    return claim


def tracker_steps(claim, documents):
    # SS-G2: four steps, each with a status (DONE / IN_PROGRESS / PENDING) and a date.
    status = claim["status"]
    needed = [d for d in documents if d["type"] in NEEDED_BEFORE_DECISION]
    complete = all(d["status"] == "RECEIVED" for d in needed)
    complete_on = max(d["date"] for d in needed) if complete else None
    order = ["INTIMATED", "DOCUMENTS_COMPLETE", "ELIGIBILITY_CHECK", "DECIDED"]
    reached = order.index(status)

    if reached >= 3:
        eligibility = "DONE"
    elif reached == 2:
        eligibility = "IN_PROGRESS"
    else:
        eligibility = "PENDING"
    return [
        {"step": "Intimated", "status": "DONE", "date": claim["created_at"].date(), "note": None},
        {"step": "Documents complete", "status": "DONE" if complete else "IN_PROGRESS",
         "date": complete_on, "note": None if complete else "Upload the documents that are still due"},
        {"step": "Eligibility check", "status": eligibility, "date": None,
         "note": "Checked by a claims officer"},
        {"step": "Decision", "status": "DONE" if reached == 3 else "PENDING",
         "date": claim["decided_on"], "note": decision_note(claim, complete, complete_on)},
    ]


def decision_note(claim, complete, complete_on):
    # What the customer reads on the Decision step (the decision is made on the staff desk).
    if claim["decision"] == "APPROVED":
        return f"Approved: INR {claim['approved_amount']:,.2f}. {claim['decision_note']}"
    if claim["decision"] == "REJECTED":
        return f"Not approved. {claim['decision_note']}"
    if complete:
        return (f"Expected by {add_working_days(complete_on, DECISION_WORKING_DAYS)} "
                "(3 working days after a complete file)")
    return None


def add_working_days(day, count):
    # Skips Saturday and Sunday (weekday() 5 and 6).
    while count > 0:
        day = day + timedelta(days=1)
        if day.weekday() < 5:
            count -= 1
    return day


def parse_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise HTTPException(422, "admissionDate must be a real date (YYYY-MM-DD)")
