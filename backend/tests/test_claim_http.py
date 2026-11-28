from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import domain.claim_slips_model  # noqa: F401
import domain.crease_samples_model  # noqa: F401
import domain.flag_archive_model  # noqa: F401
import domain.fold_exemplars_model  # noqa: F401
import domain.return_receipts_model  # noqa: F401
import domain.storage_slips_model  # noqa: F401
from core import db
from core.db import metadata
from domain.demo import FIXTURES
from domain.fold_exemplars_model import fold_exemplars


def test_claim_flow_over_http(monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False},
                           poolclass=StaticPool)
    monkeypatch.setattr(db, 'engine', engine)
    metadata.create_all(engine)
    with engine.begin() as conn:
        for table, rows in FIXTURES:
            for row in rows:
                conn.execute(table.insert().values(**row))
        # 指向借出旗面 FLAG-C3 的旧推荐已在演示数据中（REFERENCE-C3），此处确认可用。

    from core.app import app

    with TestClient(app) as client:
        tokens = {}
        for role in ('operator', 'reviewer'):
            response = client.post('/auth/login', json={'email': f'{role}@demo.test',
                                                        'password': 'DemoC0de!2026'})
            tokens[role] = {'Authorization': 'Bearer ' + response.json()['token']}

        created = client.post('/claim_slips/record-claim',
                              json={'code': 'CLAIM-24', 'depth': 3.12, 'width': 10.1, 'lines': 5},
                              headers=tokens['operator'])
        assert created.status_code == 200, created.text
        assert created.json()['status'] == '待查'

        listed = client.get('/claim_slips', headers=tokens['operator'])
        assert any(row['code'] == 'CLAIM-24' for row in listed.json())

        resolved = client.post('/claim_slips/resolve-claim',
                               json={'claim': 'CLAIM-24', 'max_distance': 1.0, 'lead_margin': 0.2},
                               headers=tokens['reviewer'])
        assert resolved.status_code == 200, resolved.text
        assert resolved.json()['status'] == '已认领'
        assert resolved.json()['flag'] == 'FLAG-C3'

        # 已认领 C3，却拿指向 B2 的旧推荐来签收，属于待查/撞旗范围，必须拒绝。
        wrong = client.post('/claim_slips/sign-claim',
                            json={'claim': 'CLAIM-24', 'guide': 'REFERENCE-0', 'receipt': 'RETURN-24'},
                            headers=tokens['reviewer'])
        assert wrong.status_code == 409

        signed = client.post('/claim_slips/sign-claim',
                             json={'claim': 'CLAIM-24', 'guide': 'REFERENCE-C3', 'receipt': 'RETURN-24'},
                             headers=tokens['reviewer'])
        assert signed.status_code == 200, signed.text
        assert signed.json()['status'] == '已签收'

        flags = client.get('/flag_archive', headers=tokens['operator']).json()
        assert next(row for row in flags if row['code'] == 'FLAG-C3')['displayed'] is False

        # 同一凭据重试不重复签收；换凭据重试被拒。
        retry = client.post('/claim_slips/sign-claim',
                            json={'claim': 'CLAIM-24', 'guide': 'REFERENCE-C3', 'receipt': 'RETURN-24'},
                            headers=tokens['reviewer'])
        assert retry.status_code == 200 and retry.json()['status'] == '已签收'
        changed = client.post('/claim_slips/sign-claim',
                              json={'claim': 'CLAIM-24', 'guide': 'REFERENCE-C3', 'receipt': 'RETURN-25'},
                              headers=tokens['reviewer'])
        assert changed.status_code == 409
