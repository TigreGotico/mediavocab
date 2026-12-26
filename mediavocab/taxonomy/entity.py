"""The kinds of an entity and of an organisation."""
from enum import Enum


class EntityKind(str, Enum):
    """The kind of an entity. It decides the fields that apply: a person has birth and
    death years, a group has members, an organisation has an ``org_kind``.
    """

    PERSON = "person"
    GROUP = "group"
    ORGANISATION = "organisation"
    SERIES = "series"        # container, not a Work (A3)
    DEVICE = "device"        # delivery channel, not a Work (A3)
    OTHER = "other"


class OrganisationKind(str, Enum):
    """What an organisation does.

    ``Entity.org_kind`` must be ``None`` for another kind of entity. An
    organisation without one logs a warning.
    """

    LABEL = "label"
    PUBLISHER = "publisher"
    STUDIO = "studio"
    BROADCASTER = "broadcaster"
    NETWORK = "network"          # umbrella grouping multiple broadcasters under shared branding
    DEVELOPER = "developer"
    STREAMING_SERVICE = "streaming_service"
    DISTRIBUTOR = "distributor"
    OTHER = "other"
