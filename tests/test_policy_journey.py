"""Scenarios 8–11. Set FEATURE_TEST_DATABASE_URL to exercise a real PostgreSQL instance."""

import asyncio
import os
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from backend.underwriting import Member, assess, period, refund

TODAY = date(2026, 11, 26)
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "birth,role,condition,since,cover,status",
    [
        ("1993-07-01", "SPOUSE", "hypertension", "2023-01-01", 1000000, "ACCEPTED"),
        ("1993-07-01", "SPOUSE", "heart disease", "2021-11-26", 1000000, "REFERRED"),
        ("1993-07-01", "SPOUSE", "heart disease", "2021-11-25", 1000000, "ACCEPTED"),
        ("1956-01-01", "SELF", None, None, 1000000, "DECLINED"),
        ("1961-11-26", "SELF", None, None, 1000000, "ACCEPTED"),
        ("2008-11-26", "SELF", None, None, 1000000, "ACCEPTED"),
        (
            (TODAY - timedelta(days=91)).isoformat(),
            "CHILD",
            None,
            None,
            1000000,
            "ACCEPTED",
        ),
        (
            (TODAY - timedelta(days=90)).isoformat(),
            "CHILD",
            None,
            None,
            1000000,
            "DECLINED",
        ),
        ("2000-11-26", "CHILD", None, None, 1000000, "DECLINED"),
        ("1991-03-14", "SELF", None, None, 2000001, "REFERRED"),
        ("1991-03-14", "SELF", "Heart attack", "2024-03-01", 1000000, "REFERRED"),
        ("1991-03-14", "SELF", "Renal failure", "2024-03-01", 1000000, "REFERRED"),
        ("1991-03-14", "SELF", "Heart disease", "2021-01-01", 1000000, "ACCEPTED"),  # over 5 years ago
    ],
)
def test_rules(birth, role, condition, since, cover, status):
    member = Member(
        name="Test",
        dob=birth,
        relationship=role,
        condition=condition,
        conditionSince=since,
    )
    assert assess([member], cover, TODAY)[0] == status


def test_dates_and_refund():
    end, deadline = period(TODAY, 30)
    assert (end, deadline) == (date(2027, 11, 25), date(2026, 12, 25))
    assert refund(Decimal("23296"), TODAY, end, TODAY) == Decimal("23232.18")


@pytest.mark.skipif(
    not os.getenv("FEATURE_TEST_DATABASE_URL"), reason="PostgreSQL URL required"
)
def test_postgres_journey(monkeypatch):
    import httpx, psycopg
    from psycopg.conninfo import make_conninfo
    from fastapi import FastAPI
    from backend import db, security
    from backend.routers import proposals, payments, policies
    from scripts.seed_policies import seed

    async def scenario():
        url = os.environ["FEATURE_TEST_DATABASE_URL"]
        schema = "test_policy_" + uuid.uuid4().hex
        async with await psycopg.AsyncConnection.connect(url, autocommit=True) as admin:
            await admin.execute("CREATE SCHEMA " + schema)
            try:
                monkeypatch.setattr(
                    db,
                    "DATABASE_URL",
                    make_conninfo(url, options="-c search_path=" + schema),
                )
                async with await db.connect() as conn:
                    for sql in ("schema.sql", "seed.sql"):
                        await conn.execute((ROOT / "database" / sql).read_text())
                    await conn.execute("""INSERT INTO users(email,mobile,password_hash) VALUES
                        ('neha.kulkarni@example.com','9000000001','test'),('priya.nair@example.com','9000000002','test')""")
                    await conn.execute("""INSERT INTO quotes(quote_ref,customer_id,plan_id,sum_insured,member_ages,
                        base_premium,family_factor,age_factor,plan_premium,discount,addons_total,taxes,total,valid_till)
                        VALUES ('Q1',1,'BG-FS',1000000,ARRAY[35,33,6],11800,1.65,1.10,21417,1071,2950,0,23296,'2026-12-02')""")
                await seed()
                await seed()
                app = FastAPI()
                for mod in (proposals, payments, policies):
                    app.include_router(mod.router)
                headers = lambda n: {
                    "Authorization": "Bearer "
                    + security.create_access_token({"id": n, "role": "CUSTOMER"})
                }
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://test",
                    headers=headers(1),
                ) as client:
                    members = [
                        {"name": name, "dob": dob, "relationship": role}
                        for name, dob, role in [
                            ("Neha", "1991-03-14", "SELF"),
                            ("Aditya", "1993-03-14", "SPOUSE"),
                            ("Aarav", "2020-03-14", "CHILD"),
                        ]
                    ]
                    members[1].update(
                        condition="hypertension", conditionSince="2023-01-01"
                    )
                    payload = dict(
                        quoteId=1,
                        members=members,
                        nomineeName="Aditya",
                        nomineeRelationship="Spouse",
                        nomineeShare=100,
                        address="Demo Street",
                        declarationAccepted=True,
                        wordingRead=True,
                    )
                    post = lambda path, body: client.post("/api/" + path, json=body)
                    assert (
                        await client.post(
                            "/api/proposals", json=payload, headers=headers(2)
                        )
                    ).status_code == 404
                    assert (
                        await post("proposals", payload | {"wordingRead": False})
                    ).status_code == 422
                    accepted = await post("proposals", payload)
                    assert (
                        accepted.status_code == 201
                        and accepted.json()["status"] == "ACCEPTED"
                    )
                    pay = dict(
                        proposalId=accepted.json()["proposalId"],
                        idempotencyKey="key1",
                        method="UPI",
                        sandboxToken="user@okbank",
                    )
                    for changes, status in [
                        (
                            {
                                "condition": "heart disease",
                                "conditionSince": "2023-01-01",
                            },
                            "REFERRED",
                        ),
                        ({"dob": "1956-01-01"}, "DECLINED"),
                    ]:
                        other = await post(
                            "proposals",
                            payload | {"members": [members[0] | changes, *members[1:]]},
                        )
                        assert other.json()["status"] == status
                        assert (
                            await post(
                                "payments",
                                pay | {"proposalId": other.json()["proposalId"]},
                            )
                        ).status_code == 409
                    failed = await post(
                        "payments",
                        pay | {"sandboxToken": "user@fail", "idempotencyKey": "fail"},
                    )
                    assert (
                        failed.json()["status"] == "FAILED"
                        and failed.json()["policyNo"] is None
                    )
                    assert len((await client.get("/api/policies")).json()["items"]) == 1
                    first, second = await asyncio.gather(
                        post("payments", pay), post("payments", pay)
                    )
                    assert sorted([first.status_code, second.status_code]) == [200, 201]
                    assert (
                        first.json() == second.json()
                        and first.json()["policyNo"] == "POL-HF-26-004581"
                    )
                    assert (
                        await post("payments", pay | {"idempotencyKey": "another-tab"})
                    ).json() == first.json()
                    page = (await client.get("/api/policies?pageSize=1")).json()
                    assert page["hasNext"] and len(page["items"]) == 1
                    new = page["items"][0]
                    assert [
                        new[k]
                        for k in (
                            "startDate",
                            "endDate",
                            "freeLookEnd",
                            "wordingVersion",
                        )
                    ] == ["2026-11-26", "2027-11-25", "2026-12-25", "2026.1"]
                    assert len(new["members"]) == 3 and new["nominee"] == "Aditya"
                    assert (
                        await client.post(
                            f"/api/policies/{new['id']}/cancel", headers=headers(2)
                        )
                    ).status_code == 404
                    old = (await client.get("/api/policies?page=2&pageSize=1")).json()[
                        "items"
                    ][0]
                    assert old["renewalDays"] == 49
                    assert (
                        await client.post(f"/api/policies/{old['id']}/cancel")
                    ).status_code == 409
                    async with await db.connect() as conn:
                        assert (
                            await (
                                await conn.execute(
                                    "SELECT count(*) n FROM payments WHERE status='SUCCESS'"
                                )
                            ).fetchone()
                        )["n"] == 1
                        await conn.execute(
                            """INSERT INTO claims(claim_no,policy_id,member_id,hospital,admission_date,mode,estimate)
                              SELECT 'test',policy_id,id,'Demo','2026-11-26','CASHLESS',1000 FROM policy_members WHERE policy_id=%s LIMIT 1""",
                            (new["id"],),
                        )
                    assert (
                        await client.post(f"/api/policies/{new['id']}/cancel")
                    ).status_code == 409
                    async with await db.connect() as conn:
                        await conn.execute("DELETE FROM claims WHERE claim_no='test'")
                    cancel = await client.post(f"/api/policies/{new['id']}/cancel")
                    assert Decimal(cancel.json()["refund"]) == Decimal("23232.18")
                    async with await db.connect() as conn:
                        await conn.execute(
                            "UPDATE quotes SET valid_till='2026-11-25' WHERE id=1"
                        )
                    assert (await post("proposals", payload)).status_code == 409
            finally:
                await admin.execute("DROP SCHEMA " + schema + " CASCADE")

    # SelectorEventLoop: psycopg's async mode cannot run on Windows' default (Proactor) loop.
    asyncio.run(scenario(), loop_factory=asyncio.SelectorEventLoop)
