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
    r"(?:HTTPS?://)?(?:WWW\.)?CREATIVECOMMONS\.ORG/"
    r"(?:LICENSES/(BY[A-Z-]*)/(\d\.\d)(?:/([A-Z]{2}|IGO)(?![A-Z]))?"
    r"|PUBLICDOMAIN/(ZERO|MARK)/)[^\s()<>,;]*"
)
_CC_WORDS = (
    (r"NON-?COMMERCIAL", "NC"),
    (r"NO-?DERIV(?:ATIVE)?S?(?:-?WORKS)?", "ND"),
    (r"SHARE-?ALIKE", "SA"),
    (r"ATTRIBUTION", "BY"),
)
# Countries with their own Creative Commons texts: code in the link -> names.
_CC_COUNTRIES = {
    "AM": "ARMENIA", "AR": "ARGENTINA", "AT": "AUSTRIA", "AU": "AUSTRALIA",
    "AZ": "AZERBAIJAN", "BE": "BELGIUM", "BG": "BULGARIA", "BR": "BRAZIL",
    "CA": "CANADA", "CH": "SWITZERLAND", "CL": "CHILE", "CN": "CHINA-MAINLAND|CHINA",
    "CO": "COLOMBIA", "CR": "COSTA-RICA", "CZ": "CZECH-REPUBLIC|CZECHIA",
    "DE": "GERMANY", "DK": "DENMARK", "EC": "ECUADOR", "EE": "ESTONIA", "EG": "EGYPT",
    "ES": "SPAIN", "FI": "FINLAND", "FR": "FRANCE", "GE": "GEORGIA", "GR": "GREECE",
    "GT": "GUATEMALA", "HK": "HONG-KONG", "HR": "CROATIA", "HU": "HUNGARY",
    "IE": "IRELAND", "IGO": "INTERGOVERNMENTAL-ORGANI[SZ]ATIONS?", "IL": "ISRAEL",
    "IN": "INDIA", "IT": "ITALY", "JP": "JAPAN", "KR": "SOUTH-KOREA|KOREA",
    "LU": "LUXEMBOURG", "MK": "NORTH-MACEDONIA|MACEDONIA", "MT": "MALTA",
    "MX": "MEXICO", "MY": "MALAYSIA", "NL": "NETHERLANDS", "NO": "NORWAY",
    "NZ": "NEW-ZEALAND", "PE": "PERU", "PH": "PHILIPPINES", "PL": "POLAND",
    "PR": "PUERTO-RICO", "PT": "PORTUGAL", "RO": "ROMANIA", "RS": "SERBIA",
    "SCOTLAND": "UK:-SCOTLAND", "SE": "SWEDEN", "SG": "SINGAPORE", "SI": "SLOVENIA",
    "TH": "THAILAND", "TW": "TAIWAN", "UG": "UGANDA",
    "UK": "(?:UK:-)?ENGLAND-(?:AND|&)-WALES|UNITED-KINGDOM", "US": "UNITED-STATES|USA",
    "VE": "VENEZUELA", "VN": "VIETNAM", "ZA": "SOUTH-AFRICA",
}
_CC_COUNTRY = "|".join(f"{names}|{code}" for code, names in _CC_COUNTRIES.items())
_CC_BY_RE = re.compile(
    r"CC-?BY(?P<terms>(?:-?(?:NC|SA|ND))*)(?=$|V?\d|[^A-Z])(?:-?V?(?P<version>\d(?:\.\d)?))?"
)
# What may follow the terms and the version and says nothing about rights.
_CC_REST_RE = re.compile(
    r"(?:,-?\d\.\d)*"
    r"(?:-(?:INTERNATIONAL|UNPORTED|GENERIC))?"
    rf"(?:-(?P<country>{_CC_COUNTRY})(?![A-Z]))?"
    r"(?:-(?:PUBLIC-)?LICEN[CS]E)?(?:-DEED)?(?:-\(REUSE-ALLOWED\))?"
    r"(?:-?\((?P<repeat>CC-?BY[^()]*)\))?[-.,;]*"
)
# "CC" must end its word or lead into a term, so "CCTV" is not a CC licence.
_CC_RE = re.compile(r"CC(?:$|[^A-Z]|BY|ZERO)")

# SPDX identifiers of the licence families below, by upper-case spelling.
_SPDX_IDS = {spdx.upper(): spdx for spdx in (
    *(f"{family}{suffix}"
      for family in ("GPL-1.0", "GPL-2.0", "GPL-3.0", "LGPL-2.0", "LGPL-2.1", "LGPL-3.0")
      for suffix in ("", "+", "-only", "-or-later")),
    "AGPL-1.0", "AGPL-1.0-only", "AGPL-1.0-or-later",
    "AGPL-3.0", "AGPL-3.0-only", "AGPL-3.0-or-later",
    "Apache-1.0", "Apache-1.1", "Apache-2.0",
    "MPL-1.0", "MPL-1.1", "MPL-2.0", "MPL-2.0-no-copyleft-exception",
    "BSD-1-Clause", "BSD-2-Clause", "BSD-3-Clause", "BSD-4-Clause",
    "BSD-2-Clause-Patent", "BSD-3-Clause-Clear", "BSD-Source-Code",
    "MIT", "MIT-0", "MIT-advertising", "MIT-Click", "MIT-CMU", "MIT-enna", "MIT-feh",
    "MIT-Festival", "MIT-Khronos-old", "MIT-Modern-Variant", "MIT-open-group",
    "MIT-STK", "MIT-testregex", "MIT-Wu", "MITNFA",
    "ISC", "ISC-Veillard", "Unlicense",
)}
# "Apache" and "BSD" are names too: a dash, a version or "License" must follow.
_VERSIONED = (
    r"(?:[AL]?GPL|APACHE|BSD|MPL)"
    r"(?:$|-| ?(?:V|VERSION )?\d(?!\d)| (?:SOFTWARE )?LICEN[CS]E)"
)
# "MIT" and "ISC" start many words, so only whole identifiers count. A notice may
# follow: "MIT, see LICENSE", "MIT © Name".
_WHOLE = (
    r"(?:MIT(?:[/ -]?X11)?|"
    + "|".join(key for key in _SPDX_IDS if key.startswith(("MIT", "ISC")))
    + r")(?:[ -]LICEN[CS]E)?"
)
_SOFTWARE_RE = re.compile(
    rf"{_VERSIONED}|UNLICENSE(?!D)"
    rf"|{_WHOLE}(?:$| ?[,;(\[©]|(?: OR | AND | ?/ ?)(?:{_VERSIONED}|UNLICENSE(?!D)|{_WHOLE}(?![A-Z])))"
)
_SPDX_VERSION_RE = re.compile(
    r"([AL]?GPL|APACHE|MPL)(?: (?:SOFTWARE )?LICEN[CS]E)?,?[ -]?(?:V|VERSION )?"
    r"(\d)(\.\d)?(?:(\+|[ -]OR[ -]LATER)|[ -](ONLY))?"
)


def _canonical(spdx: str) -> str:
    """Upper-case SPDX-like form of an identifier, a Creative Commons name or a
    Creative Commons link."""
    s = spdx.strip().upper()
    link = _CC_LINK_RE.search(s)
    if link:
        terms, version, jurisdiction, public = link.groups()
        if public:
            linked = "CC0-1.0" if public == "ZERO" else "PDM"
        else:
            linked = "-".join(filter(None, ("CC", terms.strip("-"), version, jurisdiction)))
        before = s[:link.start()].rstrip(" (<")
        after = s[link.end():].lstrip(" )>")
        s = f"{before} ({linked}) {after}".strip() if before else f"{linked} {after}".strip()
    s = re.sub(r"[\s_-]+", "-", s)
    s = re.sub(r"^CREATIVE-?COMMONS-(?=ATTRIBUTION|BY|ZERO|0)", "CC-", s)
    if _CC_RE.match(s):
        for words, term in _CC_WORDS:
            s = re.sub(words, term, s)
    return s


def _cc_terms(terms: str) -> set:
    return set(re.findall(r"NC|SA|ND", terms))


def _software_text(spdx: str) -> str:
    """Upper-case form that keeps the spaces, so "Apache Records" and
    "Apache-2.0" stay apart."""
    return " ".join(spdx.upper().replace("_", "-").split())


def _spdx_link(text: str) -> str:
    """Link to the SPDX page, or "" when the text does not name one licence."""
    name = re.sub(r"[ -]LICEN[CS]E$", "", text)
    spdx = _SPDX_IDS.get(name.replace(" ", "-"))
    version = _SPDX_VERSION_RE.fullmatch(name)
    if not spdx and version:
        family, major, minor, later, only = version.groups()
        # "LGPL 2" is 2.0 or 2.1, and "MPL 1" is 1.0 or 1.1.
        if minor or major == "3" or (major == "2" and family != "LGPL"):
            suffix = "-OR-LATER" if later else "-ONLY" if only else ""
            spdx = _SPDX_IDS.get(f"{family}-{major}{minor or '.0'}{suffix}")
    return f"https://spdx.org/licenses/{spdx}.html" if spdx else ""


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
        return bool(_CC_RE.match(_canonical(self.identifier))
                    or _SOFTWARE_RE.match(_software_text(self.identifier)))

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
        if re.fullmatch(r"CC-?(?:0|ZERO)(?:-?V?1\.0)?(?:-UNIVERSAL)?(?:-\(CC0-1\.0\))?", upper):
            return cls(
                identifier=CC0, name="Creative Commons Zero 1.0 Universal",
                url="https://creativecommons.org/publicdomain/zero/1.0/",
                attribution=False, share_alike=False,
                commercial=True, derivatives=True, is_public_domain=True,
            )
        cc_by = _CC_BY_RE.match(upper)
        if cc_by:
            terms = _cc_terms(cc_by["terms"])
            rest = _CC_REST_RE.fullmatch(upper, cc_by.end())
            repeat = _CC_BY_RE.match(rest["repeat"]) if rest and rest["repeat"] else cc_by
            if not rest or not repeat or _cc_terms(repeat["terms"]) != terms:
                # The other text can hold a condition, so it permits nothing.
                return cls(
                    identifier=s, name=s,
                    attribution=True, share_alike="SA" in terms,
                    commercial=False, derivatives=False,
                )
            version = cc_by["version"] or repeat["version"] or "4.0"
            if "." not in version:
                version += ".0"
            path = "-".join(["by"] + [term.lower() for term in ("NC", "ND", "SA") if term in terms])
            url = f"https://creativecommons.org/licenses/{path}/{version}/"
            country = next((code for code, names in _CC_COUNTRIES.items()
                            if re.fullmatch(f"{names}|{code}", rest["country"] or "")), "")
            # Version 4.0 has no texts per country.
            if country and version < "4":
                url += f"{country.lower()}/"
            else:
                country = ""
            return cls(
                identifier=s,
                name="Creative Commons " + " ".join(filter(None, (
                    path.upper(), cc_by["version"], country))),
                url=s if _CC_LINK_RE.fullmatch(s.upper()) else url,
                attribution=True,
                share_alike="SA" in terms,
                commercial="NC" not in terms,
                derivatives="ND" not in terms,
            )
        # Permissive open-source licences (GPL family, MIT, BSD, Apache, MPL).
        # These are "open" per spec §7.2 even though they're not Creative Commons.
        text = _software_text(s)
        if _SOFTWARE_RE.match(text):
            return cls(
                identifier=s, name=upper,
                url=_spdx_link(text),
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
