"""Comprehensive integration test suite for canonical reference matching and reconciliation.

Covers:
- Legacy underscore references (e.g. ANAND_0830_4Z8R)
- Stripped underscore matching (e.g. ANAND08304Z8R)
- Space-separated reference matching (e.g. VISHNU 0830 389M)
- Lowercase / mixed-case canonicalization (e.g. anand08304z8r)
- New separator-free reference format (e.g. ANAND0830K7M9Q2X6B)
- Ambiguous canonical references (collision safety -> NEEDS_REVIEW)
- Truncated references (fail-safe -> UNKNOWN_REFERENCE)
- Narration-only candidate extraction (unambiguous -> MATCHED)
- Ambiguous narration candidate references (multiple -> NEEDS_REVIEW)
- Exact amount mismatch under canonical matching
- UTR mismatch under canonical matching
- Duplicate statement credits across formats (DUPLICATE_TRANSACTION)
- Reference generator format and entropy
"""

import re
import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.hashing import hash_password
from app.models.admin_user import AdminUser
from app.models.bank_transaction import BankTransaction
from app.models.batch import Batch
from app.models.course import Course
from app.models.payment_session import PaymentSession
from app.models.payment_submission import PaymentSubmission
from app.models.statement_import import StatementImport
from app.services.reconciliation_service import ReconciliationService
from app.services.upi_service import canonicalize_reference_id, generate_reference_id

pytestmark = pytest.mark.asyncio


# -----------------------------------------------------------------------------
# Test Fixtures & Helpers
# -----------------------------------------------------------------------------

async def create_admin(db: AsyncSession) -> AdminUser:
    admin = AdminUser(
        email=f"canon_admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass123!"),
        full_name="Canonical Test Admin",
        is_active=True,
    )
    db.add(admin)
    await db.flush()
    return admin


async def create_course_and_batch(db: AsyncSession, amount_inr: int = 2500) -> tuple[Course, Batch]:
    course = Course(
        name=f"Full Stack Engineering {uuid.uuid4().hex[:6]}",
        description="Comprehensive course",
        status="ACTIVE",
    )
    db.add(course)
    await db.flush()

    batch = Batch(
        course_id=course.id,
        name=f"Cohort {uuid.uuid4().hex[:6]}",
        amount_inr=amount_inr,
        status="ACTIVE",
    )
    db.add(batch)
    await db.flush()
    return course, batch


async def create_payment_session(
    db: AsyncSession,
    course: Course,
    batch: Batch,
    reference_id: str,
    full_name: str = "Test Participant",
    amount_inr: int = 2500,
    utr: str | None = None,
) -> tuple[PaymentSession, PaymentSubmission | None]:
    ps = PaymentSession(
        full_name=full_name,
        phone="9876543210",
        email=f"{reference_id.lower()}@example.com",
        course_id=course.id,
        batch_id=batch.id,
        course_name_snapshot=course.name,
        batch_name_snapshot=batch.name,
        amount_inr=amount_inr,
        reference_id=reference_id,
        upi_id_snapshot="samagra@ibl",
        payee_name_snapshot="Samagra",
        upi_uri=f"upi://pay?pa=samagra@ibl&am={amount_inr}&tr={reference_id}",
        status="SUBMITTED" if utr else "PENDING",
    )
    db.add(ps)
    await db.flush()

    sub = None
    if utr:
        sub = PaymentSubmission(
            payment_session_id=ps.id,
            utr=utr,
            status="SUBMITTED",
            is_current=True,
        )
        db.add(sub)
        await db.flush()

    return ps, sub


async def create_statement_import_with_transactions(
    db: AsyncSession, admin: AdminUser, tx_rows: list[dict]
) -> tuple[StatementImport, list[BankTransaction]]:
    si = StatementImport(
        filename="bank_statement.csv",
        file_type="csv",
        file_size=2048,
        file_checksum_sha256=uuid.uuid4().hex,
        canonical_mapping_hash=uuid.uuid4().hex,
        column_mapping={"reference_id": {"column_index": 0}, "amount": {"column_index": 1}},
        status="COMPLETED",
        total_rows=len(tx_rows),
        valid_rows=len(tx_rows),
        imported_by=admin.id,
    )
    db.add(si)
    await db.flush()

    transactions = []
    for r in tx_rows:
        bt = BankTransaction(
            statement_import_id=si.id,
            direction=r.get("direction", "CREDIT"),
            reference_id=r.get("reference_id"),
            amount_inr=r.get("amount_inr", 2500),
            utr=r.get("utr"),
            description=r.get("description"),
            counterparty_name=r.get("counterparty_name", "Test Counterparty"),
            source="GOOGLE_PAY",
        )
        db.add(bt)
        transactions.append(bt)

    await db.flush()
    return si, transactions


# -----------------------------------------------------------------------------
# Unit Tests for Reference Generation & Canonicalization
# -----------------------------------------------------------------------------

async def test_generate_reference_id_format_and_entropy():
    """Verify new reference generation produces separator-free 9-character random token format."""
    ref = generate_reference_id("Anand J Nair", "+91 98765 0830")
    # Prefix: ANAND, phone suffix: 0830, token: 9 chars
    assert ref.startswith("ANAND0830")
    assert len(ref) == 5 + 4 + 9  # 18 chars
    # Ensure alphanumeric and uppercase only
    assert re.match(r"^[A-Z0-9]{18}$", ref)
    assert "_" not in ref
    assert "-" not in ref
    assert " " not in ref

    # Test short name
    short_ref = generate_reference_id("Li", "1234567890")
    assert short_ref.startswith("LI7890")
    assert len(short_ref) == 2 + 4 + 9

    # Test randomness / collision resistance
    refs = {generate_reference_id("Test", "9999888877") for _ in range(100)}
    assert len(refs) == 100


async def test_canonicalize_reference_id():
    """Verify canonicalize_reference_id strips non-alphanumeric and uppercases."""
    assert canonicalize_reference_id("ANAND_0830_4Z8R") == "ANAND08304Z8R"
    assert canonicalize_reference_id("VISHNU 0830 389M") == "VISHNU0830389M"
    assert canonicalize_reference_id("anand_0830_4z8r") == "ANAND08304Z8R"
    assert canonicalize_reference_id("ANAND-0830-4Z8R") == "ANAND08304Z8R"
    assert canonicalize_reference_id("  ANAND 0830 4Z8R \t ") == "ANAND08304Z8R"
    assert canonicalize_reference_id("ANAND0830K7M9Q2X6B") == "ANAND0830K7M9Q2X6B"
    assert canonicalize_reference_id(None) == ""
    assert canonicalize_reference_id("   ") == ""


# -----------------------------------------------------------------------------
# Reconciliation Integration Tests
# -----------------------------------------------------------------------------

async def test_legacy_underscore_reference_exact_match(db_session: AsyncSession):
    """Test legacy reference with underscore matches statement with same underscore."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    ref = "ANAND_0830_4Z8R"

    ps, _ = await create_payment_session(db_session, course, batch, ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": ref, "amount_inr": 2500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.status == "COMPLETED"
    assert run.matched_count == 1
    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    assert len(results.items) == 1
    assert results.items[0].status == "MATCHED"
    assert results.items[0].payment_session_public_id == ps.public_id


async def test_stripped_underscore_reconciles_legacy_session(db_session: AsyncSession):
    """UPI app stripped underscores: statement has 'ANAND08304Z8R' for DB session 'ANAND_0830_4Z8R'."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    legacy_db_ref = "ANAND_0830_4Z8R"
    bank_statement_ref = "ANAND08304Z8R"

    ps, _ = await create_payment_session(db_session, course, batch, legacy_db_ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": bank_statement_ref, "amount_inr": 2500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.status == "COMPLETED"
    assert run.matched_count == 1
    assert run.unknown_reference_count == 0

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "MATCHED"
    assert res.reason_code == "MATCHED_REFERENCE_AMOUNT"
    assert res.payment_session_public_id == ps.public_id
    assert res.bank_reference_id == bank_statement_ref
    assert res.expected_reference_id == legacy_db_ref


async def test_space_separator_reconciles_legacy_session(db_session: AsyncSession):
    """UPI app replaced underscore with spaces: statement has 'VISHNU 0830 389M' for DB session 'VISHNU_0830_389M'."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    db_ref = "VISHNU_0830_389M"
    bank_ref = "VISHNU 0830 389M"

    ps, _ = await create_payment_session(db_session, course, batch, db_ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": bank_ref, "amount_inr": 2500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 1
    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    assert results.items[0].status == "MATCHED"
    assert results.items[0].payment_session_public_id == ps.public_id


async def test_case_insensitive_matching(db_session: AsyncSession):
    """Bank statement provides lowercase reference 'anand08304z8r' for DB session 'ANAND_0830_4Z8R'."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    db_ref = "ANAND_0830_4Z8R"
    bank_ref = "anand08304z8r"

    ps, _ = await create_payment_session(db_session, course, batch, db_ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": bank_ref, "amount_inr": 2500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 1
    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    assert results.items[0].status == "MATCHED"
    assert results.items[0].payment_session_public_id == ps.public_id


async def test_new_separator_free_reference_matching(db_session: AsyncSession):
    """New reference format (e.g. ANAND0830K7M9Q2X6B) reconciles cleanly without delimiter issues."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=3500)
    new_ref = generate_reference_id("Anand J Nair", "9876540830")

    ps, _ = await create_payment_session(db_session, course, batch, new_ref, amount_inr=3500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": new_ref, "amount_inr": 3500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 1
    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    assert results.items[0].status == "MATCHED"
    assert results.items[0].payment_session_public_id == ps.public_id


async def test_ambiguous_canonical_reference_triggers_needs_review(db_session: AsyncSession):
    """Collision safety: if two sessions resolve to same canonical key, reconciliation NEVER arbitrarily selects one."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)

    # Two distinct sessions that yield the same canonical key
    ps1, _ = await create_payment_session(db_session, course, batch, "ANAND_0830_4Z8R", full_name="Anand 1")
    ps2, _ = await create_payment_session(db_session, course, batch, "ANAND08304Z8R", full_name="Anand 2")

    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": "ANAND08304Z8R", "amount_inr": 2500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    # Must NOT match either session arbitrarily!
    assert run.matched_count == 0
    assert run.needs_review_count == 1

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "NEEDS_REVIEW"
    assert res.reason_code == "AMBIGUOUS_CANONICAL_REFERENCE"
    assert res.payment_session_public_id is None


async def test_truncated_reference_fails_safe_as_unknown(db_session: AsyncSession):
    """Truncated reference in bank statement does not guess or auto-match."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    full_ref = "ANAND0830K7M9Q2X6B"
    truncated_ref = "ANAND0830"  # Truncated by bank remark limit

    await create_payment_session(db_session, course, batch, full_ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": truncated_ref, "amount_inr": 2500}]
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 0
    assert run.unknown_reference_count == 1

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "UNKNOWN_REFERENCE"
    assert res.reference_match is False
    assert res.payment_session_public_id is None


async def test_narration_only_reference_extraction(db_session: AsyncSession):
    """When reference_id column is empty, candidate reference is cleanly extracted from description narration."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    ref = "SUBIN0830ZK2V9999"

    ps, _ = await create_payment_session(db_session, course, batch, ref, amount_inr=2500)
    # reference_id is None, but narration contains the reference
    si, _ = await create_statement_import_with_transactions(
        db_session,
        admin,
        [{
            "reference_id": None,
            "description": f"UPI/CR/429810238123/{ref}/YESB0001/Payment",
            "amount_inr": 2500,
        }],
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 1
    assert run.no_reference_count == 0

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "MATCHED"
    assert res.payment_session_public_id == ps.public_id
    assert "Extracted from narration" in res.explanation


async def test_ambiguous_narration_with_multiple_candidates(db_session: AsyncSession):
    """When narration contains multiple candidate reference codes, mark as NEEDS_REVIEW."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    ref1 = "ANAND0830K7M9Q2X6B"
    ref2 = "VISHNU0830389M1234"

    await create_payment_session(db_session, course, batch, ref1, amount_inr=2500)
    await create_payment_session(db_session, course, batch, ref2, amount_inr=2500)

    si, _ = await create_statement_import_with_transactions(
        db_session,
        admin,
        [{
            "reference_id": None,
            "description": f"Transfer for both {ref1} and {ref2}",
            "amount_inr": 2500,
        }],
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 0
    assert run.needs_review_count == 1

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "NEEDS_REVIEW"
    assert res.reason_code == "AMBIGUOUS_NARRATION_REFERENCE"
    assert res.payment_session_public_id is None


async def test_amount_mismatch_with_canonical_matching(db_session: AsyncSession):
    """Reference canonicalizes and matches, but amount differs -> AMOUNT_MISMATCH."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    db_ref = "ANAND_0830_4Z8R"
    bank_ref = "ANAND08304Z8R"

    ps, _ = await create_payment_session(db_session, course, batch, db_ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session, admin, [{"reference_id": bank_ref, "amount_inr": 1500}]  # ₹1500 instead of ₹2500
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 0
    assert run.amount_mismatch_count == 1

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "AMOUNT_MISMATCH"
    assert res.reference_match is True
    assert res.amount_match is False
    assert res.payment_session_public_id == ps.public_id


async def test_utr_mismatch_with_canonical_matching(db_session: AsyncSession):
    """Reference canonicalizes, amount matches, but bank UTR differs from submission UTR -> UTR_MISMATCH."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    db_ref = "ANAND_0830_4Z8R"
    bank_ref = "ANAND08304Z8R"

    ps, _ = await create_payment_session(
        db_session, course, batch, db_ref, amount_inr=2500, utr="SUBMITTED_UTR_1111"
    )
    si, _ = await create_statement_import_with_transactions(
        db_session,
        admin,
        [{"reference_id": bank_ref, "amount_inr": 2500, "utr": "BANK_UTR_9999"}],
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 0
    assert run.utr_mismatch_count == 1

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    res = results.items[0]
    assert res.status == "UTR_MISMATCH"
    assert res.reference_match is True
    assert res.amount_match is True
    assert res.utr_match is False
    assert res.payment_session_public_id == ps.public_id


async def test_duplicate_statement_credits_canonical(db_session: AsyncSession):
    """Two credit rows in statement sharing canonical reference (one with '_', one without) flag DUPLICATE_TRANSACTION."""
    admin = await create_admin(db_session)
    course, batch = await create_course_and_batch(db_session, amount_inr=2500)
    db_ref = "ANAND_0830_4Z8R"

    ps, _ = await create_payment_session(db_session, course, batch, db_ref, amount_inr=2500)
    si, _ = await create_statement_import_with_transactions(
        db_session,
        admin,
        [
            {"reference_id": "ANAND_0830_4Z8R", "amount_inr": 2500, "utr": "UTR1"},
            {"reference_id": "ANAND08304Z8R", "amount_inr": 2500, "utr": "UTR2"},
        ],
    )

    service = ReconciliationService()
    run = await service.run_reconciliation(db_session, batch.public_id, si.public_id, admin)

    assert run.matched_count == 0
    assert run.duplicate_transaction_count == 2

    results = await service.list_results_for_run_paginated(db_session, run.public_id)
    assert len(results.items) == 2
    for r in results.items:
        assert r.status == "DUPLICATE_TRANSACTION"
        assert r.reference_match is True
        assert r.payment_session_public_id == ps.public_id
