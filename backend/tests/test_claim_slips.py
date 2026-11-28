import pytest
from fastapi import HTTPException

from domain import claim_slips_service as claims
from domain import flag_archive_service as flags
from domain.claim_slips_schemas import RecordClaim, ResolveClaim, SignClaim
from domain.crease_samples_model import crease_samples
from domain.demo import FIXTURES
from domain.flag_archive_model import flag_archive
from domain.flag_archive_schemas import ReturnFlag
from domain.fold_exemplars_model import fold_exemplars
from tests.support import make_engine

REVIEWER = {'sub': 'reviewer@demo.test', 'role': 'reviewer'}
OPERATOR = {'sub': 'operator@demo.test', 'role': 'operator'}


@pytest.fixture
def conn():
    engine = make_engine()
    with engine.begin() as connection:
        for table, rows in FIXTURES:
            for row in rows:
                connection.execute(table.insert().values(**row))
        yield connection


def borrow(conn, flag):
    conn.execute(flag_archive.update().where(flag_archive.c.code == flag).values(displayed=True))


def record(conn, code, depth=3.12, width=10.1, lines=5):
    return claims.record_claim(conn, OPERATOR, RecordClaim(code=code, depth=depth, width=width, lines=lines))


def review(conn, claim, distance=1.0, margin=0.0):
    return claims.resolve_claim(conn, REVIEWER, ResolveClaim(
        claim=claim, max_distance=distance, lead_margin=margin))


def sign(conn, claim, guide, receipt):
    return claims.sign_claim(conn, REVIEWER, SignClaim(claim=claim, guide=guide, receipt=receipt))


def guide(conn, code, sample):
    conn.execute(fold_exemplars.insert().values(code=code, sample=sample, example=sample,
                                                group_size=1, token=code))


def test_only_signed_samples_of_borrowed_flags_are_compared(conn):
    record(conn, 'CL-1')
    result = review(conn, 'CL-1')
    # 只有 FLAG-C3 借出；B2 的旧样即使更近也不参与比对。
    assert result['status'] == claims.CLAIMED
    assert result['flag'] == 'FLAG-C3'
    assert result['runner_up'] is None


def test_distance_gate_leaves_claim_for_investigation(conn):
    record(conn, 'CL-1', depth=19.9, width=99.9, lines=19)
    result = review(conn, 'CL-1', distance=0.05)
    assert result['status'] == claims.PENDING
    assert result['flag'] is None
    assert result['receipt'] is None


def test_lead_margin_gate_is_enforced(conn):
    borrow(conn, 'FLAG-B2')
    record(conn, 'CL-1', depth=3.12, width=10.1, lines=5)
    result = review(conn, 'CL-1', distance=10.0, margin=0.9)
    assert result['status'] == claims.PENDING
    assert result['runner_up'] is not None
    assert result['flag'] is None


def test_second_claim_cannot_take_an_occupied_flag(conn):
    for code in ('CL-1', 'CL-2'):
        record(conn, code)
    first = review(conn, 'CL-1')
    second = review(conn, 'CL-2')
    assert first['status'] == claims.CLAIMED and first['flag'] == 'FLAG-C3'
    assert second['status'] == claims.PENDING
    assert second['flag'] is None


def test_parked_claim_cannot_switch_to_another_flag(conn):
    record(conn, 'CL-1', depth=19.9, width=99.9, lines=19)
    parked = review(conn, 'CL-1', distance=0.05)
    assert parked['status'] == claims.PENDING and parked['candidate'] == 'FLAG-C3'
    # 另一面旗借出、且其旧样被改成恰好等于待查读数，待查单仍然只回原候选旗。
    borrow(conn, 'FLAG-B2')
    conn.execute(crease_samples.update().where(crease_samples.c.flag == 'FLAG-B2')
                 .values(depth=19.9, width=99.9, lines=19))
    retried = review(conn, 'CL-1', distance=1.0, margin=0.0)
    assert retried['status'] == claims.PENDING
    assert retried['candidate'] == 'FLAG-C3' and retried['flag'] is None


def test_unsigned_samples_never_enter_comparison(conn):
    # 一条与读数完全一致但未签认的 C3 旧样；若误用，距离会被拉成 0。
    conn.execute(crease_samples.insert().values(code='CK-RAW', flag='FLAG-C3',
                                                depth=3.12, width=10.1, lines=5, signed=False))
    record(conn, 'CL-1')
    result = review(conn, 'CL-1', distance=1.0, margin=0.0)
    assert result['status'] == claims.CLAIMED
    assert result['flag'] == 'FLAG-C3'
    assert result['distance'] > 0.005


def test_parked_claim_with_foreign_reference_is_rejected_at_sign(conn):
    record(conn, 'CL-1', depth=19.9, width=99.9, lines=19)
    parked = review(conn, 'CL-1', distance=0.05)
    assert parked['candidate'] == 'FLAG-C3'
    borrow(conn, 'FLAG-B2')
    # REFERENCE-0 的 guide 指向 B2，不是待查候选 C3。
    with pytest.raises(HTTPException) as error:
        sign(conn, 'CL-1', 'REFERENCE-0', 'RETURN-77')
    assert error.value.status_code == 409
    from core.records import get as read
    from domain.claim_slips_model import claim_slips
    assert read(conn, claim_slips, 'CL-1')['status'] == claims.PENDING


def test_signing_with_old_reference_returns_flag(conn):
    borrow(conn, 'FLAG-B2')
    record(conn, 'CL-1')
    signed = sign(conn, 'CL-1', 'REFERENCE-0', 'RETURN-77')
    assert signed['status'] == claims.SIGNED
    assert signed['flag'] == 'FLAG-B2'
    row = conn.execute(flag_archive.select().where(flag_archive.c.code == 'FLAG-B2')).mappings().first()
    assert row['displayed'] is False


def test_retry_with_same_receipt_does_not_double_sign(conn):
    borrow(conn, 'FLAG-B2')
    record(conn, 'CL-1')
    first = sign(conn, 'CL-1', 'REFERENCE-0', 'RETURN-77')
    again = sign(conn, 'CL-1', 'REFERENCE-0', 'RETURN-77')
    assert first == again and again['status'] == claims.SIGNED


def test_receipt_cannot_sign_two_claims(conn):
    borrow(conn, 'FLAG-B2')
    record(conn, 'CL-1')
    record(conn, 'CL-2')
    sign(conn, 'CL-1', 'REFERENCE-0', 'RETURN-77')
    with pytest.raises(HTTPException) as error:
        sign(conn, 'CL-2', 'REFERENCE-0', 'RETURN-77')
    assert error.value.status_code == 409


def test_signing_collision_parks_late_claim(conn):
    guide(conn, 'REF-C3', 'CK-04')
    record(conn, 'CL-1')
    record(conn, 'CL-2')
    review(conn, 'CL-1')
    sign(conn, 'CL-1', 'REF-C3', 'RETURN-77')
    late = sign(conn, 'CL-2', 'REF-C3', 'RETURN-78')
    assert late['status'] == claims.PENDING
    assert late['flag'] is None


def test_same_receipt_in_flag_return_is_idempotent(conn):
    payload = ReturnFlag(flag='FLAG-C3', receipt='RETURN-24')
    first = flags.return_flag(conn, REVIEWER, payload)
    again = flags.return_flag(conn, REVIEWER, payload)
    assert first['displayed'] is False and again['displayed'] is False

    with pytest.raises(HTTPException) as error:
        flags.return_flag(conn, REVIEWER, ReturnFlag(flag='FLAG-B2', receipt='RETURN-24'))
    assert error.value.status_code == 409
