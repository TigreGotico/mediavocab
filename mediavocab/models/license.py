"""License — typed companion to the ``Release.license`` string (spec: A7, §3.10/§7.2).

Per A7 (one source of truth per fact), the SPDX-style ``Release.license: str``
is the single canonical form; this typed view never persists and is never the
field. The free-form ``Release.license: str`` field on Release stays the
canonical persisted form (SPDX identifier, free text, or empty). The
typed ``License`` model is an ergonomic overlay for callers that want
to filter on rights without string-matching every variation
("CC-BY-SA-4.0" vs "Creative Commons Attribution-ShareAlike 4.0
International" vs "cc-by-sa-4.0").

Use :meth:`License.from_spdx` to parse an SPDX-style identifier into
a typed value, and :meth:`License.is_open` to filter by openness.
"""
from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict


# Well-known license identifier constants — SPDX-style spelling.
ALL_RIGHTS_RESERVED = "all_rights_reserved"
PUBLIC_DOMAIN = "public_domain"
CC0 = "CC0-1.0"
CC_BY = "CC-BY-4.0"
CC_BY_SA = "CC-BY-SA-4.0"
CC_BY_NC = "CC-BY-NC-4.0"
CC_BY_NC_SA = "CC-BY-NC-SA-4.0"
CC_BY_ND = "CC-BY-ND-4.0"
CC_BY_NC_ND = "CC-BY-NC-ND-4.0"

_CC_LINK_RE = re.compile(
    r"CREATIVECOMMONS\.ORG/(?:LICENSES/(BY[A-Z-]*)/(\d\.\d)(?:/([A-Z]{2}|IGO)(?![A-Z]))?"
    r"|PUBLICDOMAIN/(ZERO|MARK)/)"
)
_CC_WORDS = (
    (r"NON-?COMMERCIAL", "NC"),
    (r"NO-?DERIV(?:ATIVE)?S?(?:-?WORKS)?", "ND"),
    (r"SHARE-?ALIKE", "SA"),
    (r"ATTRIBUTION", "BY"),
)
# Version and jurisdiction after the CC-BY terms.
_CC_BY_RE = re.compile(
    r"CC-?BY(?:-?(?:NC|SA|ND))*(?:-?V?(\d\.\d)(?:-([A-Z]{2}|IGO)(?![A-Z]))?)?"
)
# "CC" must end its word or lead into a term, so "CCTV" is not a CC licence.
_CC_RE = re.compile(r"CC(?:$|[^A-Z]|BY|ZERO)")
_SOFTWARE_RE = re.compile(
    r"(?:(?:A|L)?GPL(?:$|-|V?\d)|APACHE(?:$|-|\d)|BSD(?:$|-|\d)|MPL(?:$|-|\d)"
    r"|MIT|ISC|UNLICENSE)"
)


def _canonical(spdx: str) -> str:
    """Upper-case SPDX-like form of an identifier, a Creative Commons name or a
    Creative Commons link."""
    s = spdx.strip().upper()
    link = _CC_LINK_RE.search(s)
    if link:
        terms, version, jurisdiction, public = link.groups()
        if public:
            return "CC0-1.0" if public == "ZERO" else "PDM"
        return "-".join(filter(None, ("CC", terms, version, jurisdiction)))
    s = re.sub(r"[\s_-]+", "-", s)
    s = re.sub(r"^CREATIVE-?COMMONS-(?=ATTRIBUTION|BY|ZERO|0)", "CC-", s)
    if _CC_RE.match(s):
        for words, term in _CC_WORDS:
            s = re.sub(words, term, s)
    return s


class License(BaseModel):
    """Typed companion to ``Release.license: str`` (spec: A7, §3.10/§7.2).

    A read-only overlay, never the persisted field (A7 — the SPDX string is the
    single source of truth). Captures the four orthogonal rights questions
    Creative Commons formalised plus an open / proprietary flag:

    - ``attribution`` — must credit the rights holder
    - ``share_alike`` — derivative works must use the same licence
    - ``commercial`` — commercial use permitted
    - ``derivatives`` — derivative works permitted

    The ``identifier`` field carries the SPDX-style string for
    persistence; round-trip via :meth:`from_spdx` / :attr:`identifier`.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    identifier: str = ""               # SPDX identifier or free string ("CC-BY-SA-4.0", "all_rights_reserved", "")
    name: str = ""                     # human-readable name
    url: str = ""                      # link to license text
    attribution: bool = True           # credit required (CC default)
    share_alike: bool = False          # derivatives must adopt same licence
    commercial: bool = True            # commercial use permitted
    derivatives: bool = True           # derivative works permitted
    is_public_domain: bool = False     # PD / CC0 / PDM

    def is_open(self) -> bool:
        """True iff the licence permits at least non-commercial,
        no-derivative redistribution. PD / CC0 / CC-* count as open;
        ``all_rights_reserved`` and empty do not.
        """
        if self.is_public_domain:
            return True
        canonical = _canonical(self.identifier)
        return bool(_CC_RE.match(canonical) or _SOFTWARE_RE.match(canonical))

    @classmethod
    def from_spdx(cls, spdx: str) -> "License":
        """Build a ``License`` from a SPDX-style identifier or one of
        the well-known constants in this module.

        Returns a "fully-restricted" licence for unknown / empty input
        — callers that want to distinguish *unknown* from *all rights
        reserved* should check ``identifier`` themselves.
        """
        s = (spdx or "").strip()
        if not s or s.lower() in ("all_rights_reserved", "arr", "proprietary"):
            return cls(
                identifier=s or ALL_RIGHTS_RESERVED,
                name="All Rights Reserved",
                attribution=True, share_alike=False,
                commercial=False, derivatives=False,
            )
        upper = _canonical(s)
        if upper == "PDM" or s.lower() in ("public_domain", "publicdomainmark"):
            return cls(
                identifier=s or PUBLIC_DOMAIN, name="Public Domain",
                url="https://creativecommons.org/publicdomain/mark/1.0/",
                attribution=False, share_alike=False,
                commercial=True, derivatives=True, is_public_domain=True,
            )
        if re.fullmatch(r"CC-?(?:0|ZERO)(?:-?V?1\.0)?(?:-UNIVERSAL)?", upper):
            return cls(
                identifier=CC0, name="Creative Commons Zero 1.0 Universal",
                url="https://creativecommons.org/publicdomain/zero/1.0/",
                attribution=False, share_alike=False,
                commercial=True, derivatives=True, is_public_domain=True,
            )
        cc_by = _CC_BY_RE.match(upper)
        if cc_by:
            nc = "NC" in upper
            sa = "SA" in upper
            nd = "ND" in upper
            version, jurisdiction = cc_by.groups()
            terms = "by" + "-nc" * nc + "-nd" * nd + "-sa" * sa
            url = f"https://creativecommons.org/licenses/{terms}/{version or '4.0'}/"
            if jurisdiction:
                url += f"{jurisdiction.lower()}/"
            return cls(
                identifier=s,
                name="Creative Commons " + " ".join(filter(None, (
                    terms.upper(), version, jurisdiction))),
                url=s if _CC_LINK_RE.search(s.upper()) else url,
                attribution=True,
                share_alike=sa,
                commercial=not nc,
                derivatives=not nd,
            )
        # Permissive open-source licences (GPL family, MIT, BSD, Apache, MPL).
        # These are "open" per spec §7.2 even though they're not Creative Commons.
        if _SOFTWARE_RE.match(upper):
            return cls(
                identifier=s, name=upper,
                url="https://spdx.org/licenses/",
                attribution=True,
                # GPL / LGPL / AGPL are copyleft → share-alike-like.
                share_alike=upper.startswith(("GPL", "LGPL", "AGPL")),
                commercial=True, derivatives=True,
            )

        # Unknown — preserve the string, default to fully-restricted.
        return cls(
            identifier=s, name=s,
            attribution=True, share_alike=False,
            commercial=False, derivatives=False,
        )


# ---------------------------------------------------------------------------
# Free-function predicates (spec §7.2 — operate directly on SPDX strings)
# ---------------------------------------------------------------------------

def is_open(spdx: str) -> bool:
    """True for SPDX identifiers in the open-licence family (CC0, CC-BY*,
    CC-BY-SA*, GPL family, Apache, MIT, BSD, MPL, ISC, public_domain, PDM).
    """
    return License.from_spdx(spdx).is_open()


def is_public_domain(spdx: str) -> bool:
    """True for public-domain / CC0 / PDM identifiers."""
    return License.from_spdx(spdx).is_public_domain


def requires_attribution(spdx: str) -> bool:
    """True for any licence requiring credit; unknown / unrecognised defaults
    to True (conservative).
    """
    return License.from_spdx(spdx).attribution


def allows_commercial(spdx: str) -> bool:
    """False for NC variants and unknown identifiers; True for permissive."""
    return License.from_spdx(spdx).commercial


def allows_derivatives(spdx: str) -> bool:
    """False for ND variants and unknown identifiers; True otherwise."""
    return License.from_spdx(spdx).derivatives


def allows_share_alike(spdx: str) -> bool:
    """True for SA variants (CC-BY-SA*) and copyleft (GPL family)."""
    return License.from_spdx(spdx).share_alike
