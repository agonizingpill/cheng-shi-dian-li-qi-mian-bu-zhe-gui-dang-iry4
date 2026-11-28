from sqlalchemy import select

from core.records import get, need, update, insert, scan
from domain.claim_slips_model import claim_slips, PENDING, CLAIMED, SIGNED
from domain.flag_archive_model import flag_archive
from domain.crease_samples_model import crease_samples
from domain.fold_exemplars_model import fold_exemplars
from domain.return_receipts_model import return_receipts, CLAIM
from domain.learning import rank_flags


def _receipt(conn, code, lock=False):
    query = select(return_receipts).where(return_receipts.c.code == code)
    if lock:
        query = query.with_for_update()
    row = conn.execute(query).mappings().first()
    return dict(row) if row is not None else None


def _occupant(conn, flag_code, claim_code):
    """同一面旗上已经先办成的认领单，用来判定撞旗。"""
    row = conn.execute(select(claim_slips.c.code).where(
        claim_slips.c.code != claim_code,
        claim_slips.c.flag == flag_code,
        claim_slips.c.status.in_((CLAIMED, SIGNED)))).first()
    return row[0] if row is not None else None


def _park(conn, slip, reason, **checked):
    """退回待查：清掉旗号，只保留读数与比对记录，之后不得改认别的旗面。"""
    return update(conn, claim_slips, slip['code'], status=PENDING, flag=None,
                  reviewed=True, reason=reason, **checked)


def record_claim(conn, user, data):
    need(0 < data.depth <= 20 and 0 < data.width <= 100 and 1 <= data.lines <= 20, '折痕读数越界')
    need(conn.scalar(select(claim_slips.c.code).where(claim_slips.c.code == data.code)) is None,
         f'认领单 {data.code} 已存在')
    insert(conn, claim_slips, **data.model_dump(), status=PENDING, reviewed=False)
    return get(conn, claim_slips, data.code)


def _borrowed_references(conn):
    """只取仍在借出的旗面上已签认的旧样；未签认或已归还旗面的旧样不参与比对。"""
    displayed = {row['code'] for row in scan(conn, flag_archive) if row['displayed']}
    references = [row for row in scan(conn, crease_samples)
                  if row['signed'] and row['flag'] in displayed]
    return displayed, references


def resolve_claim(conn, user, data):
    slip = get(conn, claim_slips, data.claim, lock=True)
    need(slip['status'] != SIGNED, '认领单已签收，不能重开比对')
    need(slip['status'] != CLAIMED, '认领单已认领，请凭旧推荐签收')
    need(data.max_distance >= 0 and data.lead_margin >= 0, '复核门槛不能为负')

    _, references = _borrowed_references(conn)
    ranked = rank_flags(slip, references)
    if slip['reviewed']:
        # 待查读数只能回到原来的候选旗面，不得改认别的旗；当时没有候选就继续留待查。
        ranked = [item for item in ranked if slip['candidate'] and item['flag'] == slip['candidate']]
        if not ranked:
            return _park(conn, slip, '待查读数不得改认其他旗面',
                         candidate=slip['candidate'], distance=slip['distance'],
                         margin=slip['margin'], runner_up=slip['runner_up'],
                         max_distance=data.max_distance, lead_margin=data.lead_margin)
    if not ranked:
        return _park(conn, slip, '没有可比对的借出旗面旧样',
                     candidate=None, distance=None, margin=None, runner_up=None,
                     max_distance=data.max_distance, lead_margin=data.lead_margin)

    best = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    margin = second['distance'] - best['distance'] if second is not None else None
    checked = dict(candidate=best['flag'], distance=best['distance'], margin=margin,
                   runner_up=second['flag'] if second else None,
                   max_distance=data.max_distance, lead_margin=data.lead_margin)

    # 复核员的门槛：最像的旗得够近；有第二名时还要拉开足够的领先幅度。
    if best['distance'] > data.max_distance:
        return _park(conn, slip, '最像旗面的距离未过门槛', **checked)
    if second is not None and margin < data.lead_margin:
        return _park(conn, slip, '与第二名的领先幅度未过门槛', **checked)

    # 锁住候选旗面后再判定撞旗：先锁到先办成的认领单得旗，余单退回待查，不拿次名顶上。
    flag = get(conn, flag_archive, best['flag'], lock=True)
    if not flag['displayed']:
        return _park(conn, slip, '候选旗面已不在借出状态', **checked)
    occupant = _occupant(conn, flag['code'], slip['code'])
    if occupant is not None:
        return _park(conn, slip, f'撞旗：{flag["code"]} 已由 {occupant} 先办成', **checked)

    return update(conn, claim_slips, slip['code'], status=CLAIMED, flag=flag['code'],
                  reviewed=True, reason=None, **checked)


def sign_claim(conn, user, data):
    slip = get(conn, claim_slips, data.claim, lock=True)
    if slip['status'] == SIGNED:
        # 同一凭据重试回放原结果；换了凭据就不是重试。
        need(slip['receipt'] == data.receipt, '认领单已签收，归还凭据不一致')
        return slip
    need(data.receipt.startswith('RETURN-'), '缺少归还凭据')

    guide = get(conn, fold_exemplars, data.guide)
    sample = get(conn, crease_samples, guide['sample'])
    flag = get(conn, flag_archive, sample['flag'], lock=True)

    if slip['status'] == CLAIMED:
        need(slip['flag'] == flag['code'], '旧推荐指向的旗面与已认领旗号不符')
    if slip['status'] == PENDING and slip['candidate'] is not None:
        need(slip['candidate'] == flag['code'], '待查读数不得改认其他旗面')

    existing = _receipt(conn, data.receipt, lock=True)
    if existing is not None:
        need(existing['flag'] == flag['code'], '归还凭据已用于其他旗面')
        need(existing['kind'] == CLAIM and existing['ref'] == slip['code'], '归还凭据已用于其他签收')
        return slip

    occupant = _occupant(conn, flag['code'], slip['code'])
    if occupant is not None:
        return _park(conn, slip, f'撞旗：{flag["code"]} 已由 {occupant} 先办成',
                     candidate=flag['code'], distance=slip['distance'],
                     margin=slip['margin'], runner_up=slip['runner_up'],
                     max_distance=slip['max_distance'], lead_margin=slip['lead_margin'],
                     guide=data.guide)
    if not flag['displayed']:
        return _park(conn, slip, '旗面已不在借出状态，无法签收',
                     candidate=flag['code'], distance=slip['distance'],
                     margin=slip['margin'], runner_up=slip['runner_up'],
                     max_distance=slip['max_distance'], lead_margin=slip['lead_margin'],
                     guide=data.guide)

    update(conn, flag_archive, flag['code'], displayed=False)
    conn.execute(return_receipts.insert().values(code=data.receipt, flag=flag['code'],
                                                 kind=CLAIM, ref=slip['code']))
    return update(conn, claim_slips, slip['code'], status=SIGNED, flag=flag['code'],
                  candidate=flag['code'], guide=data.guide, receipt=data.receipt,
                  reviewed=True, reason=None)
