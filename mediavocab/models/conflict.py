"""One disagreement between two records."""
from typing import Any
from pydantic import BaseModel, ConfigDict


class Conflict(BaseModel):
    """An identity field where two records disagree.

    A value that only one record has is no conflict.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    field: str
    ours: Any = None
    theirs: Any = None
