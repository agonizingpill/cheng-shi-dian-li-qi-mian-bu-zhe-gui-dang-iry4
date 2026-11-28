from sqlalchemy import CheckConstraint, Column, ForeignKey, String, Table

from core.db import metadata

# 归还凭据账：一张凭据只指向一面旗、一个签收动作，重试时按凭据回放，不重复签收。
FLAG = 'flag'
CLAIM = 'claim'

return_receipts = Table('return_receipts', metadata,
    Column('code', String(160), primary_key=True),
    Column('flag', String(64), ForeignKey('flag_archive.code'), nullable=False),
    Column('kind', String(16), nullable=False),
    Column('ref', String(64), nullable=True),
    CheckConstraint("kind IN ('flag','claim')"),
)
