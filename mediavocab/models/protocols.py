"""The interface of a metadata provider.

A registry and a dispatcher belong to the package that runs the providers.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import ClassVar, List, Optional, Set

from pydantic import BaseModel, ConfigDict, Field

from mediavocab.models.external_ids import ExternalIds
from mediavocab.models.signals import Signals, SignalConflict
from mediavocab.taxonomy import MediaType, PlaybackType
from mediavocab.taxonomy.genre import KNOWN_GENRES

_LOG = logging.getLogger(__name__)


class ProviderMatch(BaseModel):
    """The answer of one provider to a ``Signals`` query."""

    model_config = ConfigDict(extra="forbid")

    provider: str
    confidence: float = Field(ge=0.0, le=1.0)
    signals: Signals = Field(default_factory=Signals)
    external_ids: ExternalIds = Field(default_factory=ExternalIds)


class ResolutionConflict(BaseModel):
    """A provider answer that was dropped, because it disagreed with the accepted result."""

    model_config = ConfigDict(extra="forbid")

    provider: str
    against: str
    fields: List[SignalConflict] = Field(default_factory=list)


class MetadataProvider(ABC):
    """The base class of a metadata provider.

    A provider declares ``media``, ``playback_type`` and ``genre_filter``, and an
    empty set admits every query. A query passes ``media`` and ``playback_type``
    when it has no value for them or its value is in the set. It passes
    ``genre_filter`` only when it shares a genre with it, so a query without genres
    does not.
    """

    name: ClassVar[str] = ""
    media: ClassVar[Set[MediaType]] = set()
    playback_type: ClassVar[Set[PlaybackType]] = set()
    genre_filter: ClassVar[Set[str]] = set()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.genre_filter:
            for g in cls.genre_filter:
                if g not in KNOWN_GENRES:
                    _LOG.warning(
                        "MetadataProvider %r: genre_filter value %r is not in "
                        "KNOWN_GENRES — check spelling (expected lowercase_underscore)",
                        cls.__name__, g,
                    )

    @abstractmethod
    def is_available(self) -> bool:
        """True iff the provider has its configuration / credentials / dependencies."""

    @abstractmethod
    def lookup(self, signals: Signals) -> Optional[ProviderMatch]:
        """Return the single best match for `signals`, or `None`."""

    def matches(self, signals: Signals) -> bool:
        """Default three-axis routing test."""
        return _three_axis_gate(
            self.media, self.playback_type, self.genre_filter,
            signals,
        )


def _three_axis_gate(
    media: Set[MediaType],
    playback_type: Set[PlaybackType],
    genre_filter: Set[str],
    signals: Signals,
) -> bool:
    """True if the sets that a provider declares admit the query."""
    if media and signals.medium and signals.medium not in media:
        return False
    if playback_type and signals.playback_type and signals.playback_type not in playback_type:
        return False
    if genre_filter:
        # Lower case without end spaces, as a Work stores its genres.
        tags = {genre.strip().lower() for genre in signals.content_genres or []}
        if tags.isdisjoint(genre.strip().lower() for genre in genre_filter):
            return False
    return True


def provider_matches(provider: MetadataProvider, signals: Signals) -> bool:
    """Standalone gate, callable on any object declaring the three ClassVars."""
    return _three_axis_gate(
        getattr(provider, "media", None) or set(),
        getattr(provider, "playback_type", None) or set(),
        getattr(provider, "genre_filter", None) or set(),
        signals,
    )
