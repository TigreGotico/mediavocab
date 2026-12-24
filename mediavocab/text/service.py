"""The name of a media service in a request."""
from __future__ import annotations

from collections.abc import Sequence

from ovos_spec_tools import strip_samples


def service_queries(title: str, name: str, phrases: Sequence[str]) -> list[str]:
    """The texts to compare with a result, best first.

    "queen on spotify" gives "queen". Without a preposition the name can be a part of
    the title, so "spotify sessions" gives itself and "sessions". The name alone gives
    nothing.

    ``phrases`` are what the caller's ``.voc`` file holds for the language of the request
    ("on spotify", "at spotify"), and ``name`` only what that file also removes by itself:
    "sound cloud", removed only after a preposition, stays in ``phrases``.
    """
    title = " ".join(title.split())
    short = " ".join(strip_samples(title, [name, *phrases]).split())
    endings = tuple(f" {p.lower()}" for p in phrases if p.lower() != name.lower())
    if not short or title.lower().endswith(endings):
        return [short] if short else []
    return list(dict.fromkeys((title, short)))
