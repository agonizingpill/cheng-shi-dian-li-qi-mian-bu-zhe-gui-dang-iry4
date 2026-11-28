from sqlalchemy import create_engine

import domain.claim_slips_model  # noqa: F401
import domain.crease_samples_model  # noqa: F401
import domain.flag_archive_model  # noqa: F401
import domain.fold_exemplars_model  # noqa: F401
import domain.return_receipts_model  # noqa: F401
import domain.storage_slips_model  # noqa: F401
from core.db import metadata


def make_engine():
    engine = create_engine('sqlite://')
    metadata.create_all(engine)
    return engine
