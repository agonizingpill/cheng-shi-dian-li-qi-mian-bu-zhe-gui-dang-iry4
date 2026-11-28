from typing import Annotated

from pydantic import BaseModel, ConfigDict, FiniteFloat, StringConstraints

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]

class RecordClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    depth: FiniteFloat
    width: FiniteFloat
    lines: int


class ResolveClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: Code
    max_distance: FiniteFloat
    lead_margin: FiniteFloat


class SignClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: Code
    guide: Code
    receipt: Code
