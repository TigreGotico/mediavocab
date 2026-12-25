"""The roles of credits and the kinds of relations."""
from enum import Enum


class RelationRole(str, Enum):
    """What an entity did on a work or a release. ``CREATOR`` is the general role. A
    channel is an entity or a work, not a role.
    """

    CREATOR = "creator"

    # Music
    PERFORMER = "performer"
    COMPOSER = "composer"
    LYRICIST = "lyricist"
    PRODUCER = "producer"
    FEATURING = "featuring"
    REMIXER = "remixer"
    CONDUCTOR = "conductor"     # leads orchestral performance — not the composer
    ARRANGER = "arranger"       # re-orchestrates an existing composition
    DJ = "dj"                   # selects and mixes a continuous set

    # Film and TV
    DIRECTOR = "director"
    SCREENWRITER = "screenwriter"
    ACTOR = "actor"
    CINEMATOGRAPHER = "cinematographer"
    EDITOR = "editor"

    # Book and comic
    AUTHOR = "author"
    ILLUSTRATOR = "illustrator"
    TRANSLATOR = "translator"
    NARRATOR = "narrator"

    # Podcast and radio
    HOST = "host"
    GUEST = "guest"
    CURATOR = "curator"

    # Game
    DEVELOPER = "developer"
    PORTER = "porter"

    # Release infrastructure
    PUBLISHER = "publisher"
    LABEL = "label"
    DISTRIBUTOR = "distributor"

    OTHER = "other"


class CreditSection(str, Enum):
    """The part of the credits that names an entity: principals, guests or staff."""

    PRINCIPAL = "principal"
    GUEST = "guest"
    STAFF = "staff"


class WorkRelationKind(str, Enum):
    """How a work relates to another work. There is no ``EPISODE_OF``: ``season``,
    ``episode`` and ``series_title`` say that.
    """

    COVERS = "covers"
    SAMPLES = "samples"
    ADAPTED_FROM = "adapted_from"
    SEQUEL_TO = "sequel_to"
    PREQUEL_TO = "prequel_to"
    PART_OF = "part_of"            # ad-hoc thematic / curatorial grouping
    LIVE_VERSION = "live_version"
    REMIX_OF = "remix_of"
    MIX_OF = "mix_of"               # a DJ set / continuous mix sequences this source Work
    SOUNDTRACK_FOR = "soundtrack_for"
    BONUS_FOR = "bonus_for"
    TRAILER_FOR = "trailer_for"     # promo cut (ContentForm.TRAILER) → the work it promotes
    REACTION_TO = "reaction_to"     # commentary (ContentForm.REACTION) → the work it reacts to
    CLIP_OF = "clip_of"             # short excerpt (ContentForm.EXCERPT/SOCIAL_CLIP) → source work
    FANEDIT_OF = "fanedit_of"
    DLC_FOR = "dlc_for"
    EXPANSION_OF = "expansion_of"
    DERIVED_FROM = "derived_from"   # generic catch-all; cross-channel reissues, remasters


class ReleaseRelationKind(str, Enum):
    """How a release relates to another release."""

    SUPERSEDES = "supersedes"
    PORT_OF = "port_of"
    MIRROR_OF = "mirror_of"
    REMASTER_OF = "remaster_of"   # remastered edition of an earlier release (no obsolescence)
    REISSUE_OF = "reissue_of"     # re-release of an earlier edition (no obsolescence)
    DERIVED_FROM = "derived_from"
