"""Predicates that code outside this package routes on."""
from __future__ import annotations

from mediavocab.taxonomy import EntityKind, MediaType, StreamMode
from mediavocab.models.entity import Entity
from mediavocab.models.work import Release


def is_not_media(media_type: MediaType) -> bool:
    """True if ``media_type`` is ``NOT_MEDIA``.

    No ``Work`` holds it, so call this on ``Signals.medium`` or a ``MediaType``.
    """
    return media_type == MediaType.NOT_MEDIA


def is_generic(media_type: MediaType) -> bool:
    """True if `media_type` is the transient GENERIC marker (type unknown)."""
    return media_type == MediaType.GENERIC


def is_control(media_type: MediaType) -> bool:
    """True if `media_type` is the playback-control sentinel."""
    return media_type == MediaType.CONTROL


def is_device_entity(entity: Entity) -> bool:
    """True if the entity is a physical playback endpoint (smart speaker,
    cast target, smart plug, console). Not a Work — a routing destination.
    """
    return entity.kind == EntityKind.DEVICE


def is_continuous_release(release: Release) -> bool:
    """True if the Release streams without a defined end (radio, IPTV)."""
    return release.stream_mode == StreamMode.CONTINUOUS
