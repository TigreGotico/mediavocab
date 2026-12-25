"""Participants in a work, their credits and their memberships."""
import logging
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mediavocab.models._checked import Checked
from mediavocab._iso_date import iso_compare
from mediavocab.taxonomy import (
    EntityKind,
    OrganisationKind,
    MembershipKind,
    TemporalState,
    RelationRole,
    CreditSection,
)


_CFG = ConfigDict(extra="forbid", populate_by_name=True, validate_assignment=True)
_LOG = logging.getLogger(__name__)


class EntityRef(BaseModel):
    """A pointer to an entity.

    ``localized_names`` holds ``(name, ISO 639-1)`` pairs for a match across
    languages. No hash reads them.
    """

    model_config = _CFG

    name: str
    kind: EntityKind
    external_ids: Dict[str, str] = Field(default_factory=dict)
    localized_names: List[Tuple[str, str]] = Field(default_factory=list)


class Membership(Checked):
    """The membership of an entity in a group over a time.

    ``kind`` is the role and ``temporal`` the state in time. ``date_to = None``
    does not mean current: read ``temporal``.
    """

    model_config = _CFG

    entity: EntityRef
    roles: List[str] = Field(default_factory=list)
    kind: MembershipKind = MembershipKind.MEMBER
    temporal: TemporalState = TemporalState.ACTIVE
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    note: Optional[str] = None

    @model_validator(mode="after")
    def _check(self) -> "Membership":
        # A5: date_to=None does not mean current — an ACTIVE membership must
        # leave date_to open; a closed date_to contradicts ACTIVE.
        if self.temporal == TemporalState.ACTIVE and self.date_to is not None:
            raise ValueError("ACTIVE membership must have date_to=None")
        if (
            self.date_from is not None
            and self.date_to is not None
            and iso_compare(self.date_to, self.date_from) < 0
        ):
            raise ValueError("date_to precedes date_from")
        return self


class Credit(BaseModel):
    """What an entity did on one work.

    The order of the list is the order of the credits. ``role`` is a free label,
    such as "ADR Director", and ``relation_role`` the typed role. A visible
    disagreement between them logs a warning.
    """

    model_config = _CFG

    entity: EntityRef
    role: str = ""
    relation_role: Optional[RelationRole] = None
    section: CreditSection = CreditSection.PRINCIPAL
    note: Optional[str] = None

    @model_validator(mode="after")
    def _check_role_consistency(self) -> "Credit":
        # Warn, never reject (§5.2): cross-provider ingestion carries raw
        # provider labels before relation_role is mapped; a hard reject would
        # lose data (same warn-not-reject discipline as org_kind, §4.5).
        if not self.relation_role and self.role:
            _LOG.warning(
                "Credit.relation_role not set for role=%r — consider mapping "
                "to a RelationRole value for cross-provider interop",
                self.role,
            )
        elif self.role and self.relation_role:
            role_norm = self.role.lower().replace(" ", "_").replace("-", "_")
            rr_val = self.relation_role.value.lower()
            if rr_val not in role_norm and role_norm not in rr_val:
                _LOG.warning(
                    "Credit role mismatch: role=%r does not obviously match "
                    "relation_role=%r — consider aligning them",
                    self.role, self.relation_role.value,
                )
        return self


class Entity(Checked):
    """A participant that is not a work: a person, group, organisation, series or device."""

    model_config = _CFG

    name: str
    kind: EntityKind
    org_kind: Optional[OrganisationKind] = None      # required iff kind == ORGANISATION
    aliases: List[str] = Field(default_factory=list)

    # PERSON-only
    birth_year: Optional[int] = None
    death_year: Optional[int] = None

    # GROUP / SERIES
    memberships: List[Membership] = Field(default_factory=list)

    # Hierarchy
    part_of: Optional[EntityRef] = None

    # Lifecycle (no `status` scalar — group lifecycle is `formed` /
    # `disbanded` / `years_active`, and a member's state is the orthogonal
    # Membership.temporal pair, A5; a separate status would double-write, A7)
    years_active: List[str] = Field(default_factory=list)
    formed: Optional[str] = None
    disbanded: Optional[str] = None

    external_ids: Dict[str, str] = Field(default_factory=dict)
    extra: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self) -> "Entity":
        # §4.5 warn-not-reject: an ORGANISATION with no org_kind yet is
        # incomplete (not wrong) and must survive cross-provider ingestion;
        # org_kind on a non-ORGANISATION is a contradiction and is rejected.
        if self.kind == EntityKind.ORGANISATION and self.org_kind is None:
            _LOG.warning(
                "Entity(kind=ORGANISATION, name=%r) has no org_kind — "
                "set org_kind to LABEL, STUDIO, PUBLISHER, etc. when known",
                self.name,
            )
        if self.kind != EntityKind.ORGANISATION and self.org_kind is not None:
            raise ValueError("org_kind is only valid for ORGANISATION entities")
        if self.kind != EntityKind.PERSON and (
            self.birth_year is not None or self.death_year is not None
        ):
            raise ValueError("birth_year / death_year are PERSON-only")
        if (
            self.birth_year is not None
            and self.death_year is not None
            and self.death_year < self.birth_year
        ):
            raise ValueError("death_year precedes birth_year")
        return self
