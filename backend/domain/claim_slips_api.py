from fastapi import APIRouter, Depends

from core.auth import actor, allow
from core.audit import record
from core.db import transaction
from core.records import scan
from domain import claim_slips_service as service
from domain.claim_slips_model import claim_slips
from domain.claim_slips_schemas import RecordClaim, ResolveClaim, SignClaim

router = APIRouter()


@router.get('/claim_slips')
def list_claim_slips(user=Depends(actor)):
    with transaction() as conn:
        return scan(conn, claim_slips)


@router.post('/claim_slips/record-claim')
def record_claim(data: RecordClaim, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.record_claim(conn, user, data)
        record(conn, user, 'claim_slips.record_claim')
        return output


@router.post('/claim_slips/resolve-claim')
def resolve_claim(data: ResolveClaim, user=Depends(actor)):
    allow(user, ('reviewer',))
    with transaction() as conn:
        output = service.resolve_claim(conn, user, data)
        record(conn, user, 'claim_slips.resolve_claim')
        return output


@router.post('/claim_slips/sign-claim')
def sign_claim(data: SignClaim, user=Depends(actor)):
    allow(user, ('reviewer',))
    with transaction() as conn:
        output = service.sign_claim(conn, user, data)
        record(conn, user, 'claim_slips.sign_claim')
        return output
