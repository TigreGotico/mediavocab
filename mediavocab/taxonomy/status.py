"""The life state of a work and the delivery of a release."""
from enum import Enum


class ReleaseStatus(str, Enum):
    """The life state of a work or a release. No hash reads it. A merge keeps the
    first of these that a record states: released, withdrawn, announced, in
    production, cancelled, unknown.

    ``WITHDRAWN`` came out and was pulled. ``CANCELLED`` never came out.
    """

    RELEASED = "released"
    ANNOUNCED = "announced"
    IN_PRODUCTION = "in_production"
    CANCELLED = "cancelled"
    WITHDRAWN = "withdrawn"
    UNKNOWN = "unknown"


class StreamMode(str, Enum):
    """How a release is delivered.

    - ``ON_DEMAND``: a fixed runtime, to play again: a film, an episode, a track.
    - ``LIVE``: an event that is broadcast as it happens, such as a match. A later
      copy of it is an ``ON_DEMAND`` release of the same work.
    - ``CONTINUOUS``: a stream without an end, such as a radio station. It has no
      runtime.
    """

    ON_DEMAND = "on_demand"
    LIVE = "live"
    CONTINUOUS = "continuous"
