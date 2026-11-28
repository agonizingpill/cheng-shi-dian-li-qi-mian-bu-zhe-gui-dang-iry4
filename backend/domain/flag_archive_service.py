from sqlalchemy import select

from core.records import get, need, update
from domain.flag_archive_model import flag_archive
from domain.return_receipts_model import return_receipts, FLAG


def _receipt(conn, code, lock=False):
    query = select(return_receipts).where(return_receipts.c.code == code)
    if lock:
        query = query.with_for_update()
    row = conn.execute(query).mappings().first()
    return dict(row) if row is not None else None


def return_flag(conn, user, data):
    old = get(conn, flag_archive, data.flag, lock=True)
    need(data.receipt.startswith('RETURN-'), '旗面未借出或缺少归还凭据')

    # 同一归还凭据重试：按原旗面回放，不重复签收。
    seen = _receipt(conn, data.receipt, lock=True)
    if seen is not None:
        need(seen['kind'] == FLAG and seen['flag'] == data.flag, '归还凭据已用于其他旗面')
        if old['displayed']:
            update(conn, flag_archive, data.flag, displayed=False)
        return get(conn, flag_archive, data.flag)

    need(old['displayed'], '旗面未借出或缺少归还凭据')
    update(conn, flag_archive, data.flag, displayed=False)
    conn.execute(return_receipts.insert().values(code=data.receipt, flag=data.flag, kind=FLAG))
    return get(conn, flag_archive, data.flag)
