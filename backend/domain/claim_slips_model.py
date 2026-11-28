from sqlalchemy import Boolean, CheckConstraint, Column, Float, ForeignKey, Integer, String, Table

from core.db import metadata

# 认领单：散场后掉了签的旗面。先只把折深、折距、平行线数记在认领单上；
# 旗号要等复核比对通过，或凭旧推荐签收后才落单，待查单永远不挂旗号。
PENDING = '待查'
CLAIMED = '已认领'
SIGNED = '已签收'

claim_slips = Table('claim_slips', metadata,
    Column('code', String(64), primary_key=True),
    Column('depth', Float, nullable=False),
    Column('width', Float, nullable=False),
    Column('lines', Integer, nullable=False),
    Column('status', String(16), nullable=False),
    Column('candidate', String(64), ForeignKey('flag_archive.code'), nullable=True),
    Column('flag', String(64), ForeignKey('flag_archive.code'), nullable=True),
    Column('distance', Float, nullable=True),
    Column('margin', Float, nullable=True),
    Column('runner_up', String(64), ForeignKey('flag_archive.code'), nullable=True),
    Column('max_distance', Float, nullable=True),
    Column('lead_margin', Float, nullable=True),
    Column('guide', String(64), ForeignKey('fold_exemplars.code'), nullable=True),
    Column('receipt', String(160), nullable=True, unique=True),
    Column('reviewed', Boolean, nullable=False),
    Column('reason', String(160), nullable=True),
    CheckConstraint('depth > 0'),
    CheckConstraint('width > 0'),
    CheckConstraint('lines > 0'),
    CheckConstraint("status IN ('待查','已认领','已签收')"),
    CheckConstraint("(status = '待查' AND flag IS NULL) OR (status IN ('已认领','已签收') AND flag IS NOT NULL)"),
    CheckConstraint("(status = '已签收') = (receipt IS NOT NULL)"),
)
