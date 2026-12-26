"""The role and the time state of a membership."""
from enum import Enum


class MembershipKind(str, Enum):
    """The role of a member. ``SESSION`` covers session musicians and guests of the
    roster; a guest on one recording is ``Credit.section``.
    """

    MEMBER = "member"     # principal member of the group
    TOURING = "touring"   # touring / live member only; not on studio recordings
    SESSION = "session"   # session musician or one-off guest contributor


class TemporalState(str, Enum):
    """The state of a membership in time.

    The last member of a defunct band has ``INACTIVE_GROUP`` and no ``date_to``.
    """

    ACTIVE = "active"                  # membership ongoing
    ENDED = "ended"                    # membership ended; date_to may be known or unknown
    INACTIVE_GROUP = "inactive_group"  # group is dormant or disbanded; state at inactivity preserved
