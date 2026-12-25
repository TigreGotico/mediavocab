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
# Countries with their own Creative Commons texts: code in the link -> names and
# versions (source: github.com/creativecommons/cc-legal-tools-data, docs/licenses).
_CC_COUNTRIES = {
    "AM": ("ARMENIA", "3.0"),
    "AR": ("ARGENTINA", "2.5"),
    "AT": ("AUSTRIA", "2.0 3.0"),
    "AU": ("AUSTRALIA", "2.0 2.1 2.5 3.0"),
    "AZ": ("AZERBAIJAN", "3.0"),
    "BE": ("BELGIUM", "2.0"),
    "BG": ("BULGARIA", "2.5"),
    "BR": ("BRAZIL", "2.0 2.5 3.0"),
    "CA": ("CANADA", "2.0 2.1 2.5 3.0"),
    "CH": ("SWITZERLAND", "2.5 3.0"),
    "CL": ("CHILE", "2.0 3.0"),
    "CN": ("CHINA-MAINLAND|CHINA", "2.5 3.0"),
    "CO": ("COLOMBIA", "2.5"),
    "CR": ("COSTA-RICA", "3.0"),
    "CZ": ("CZECH-REPUBLIC|CZECHIA", "3.0"),
    "DE": ("GERMANY", "2.0 3.0"),
    "DK": ("DENMARK", "2.5"),
    "EC": ("ECUADOR", "3.0"),
    "EE": ("ESTONIA", "3.0"),
    "EG": ("EGYPT", "3.0"),
    "ES": ("SPAIN", "2.0 2.1 2.5 3.0"),
    "FI": ("FINLAND", "1.0"),
    "FR": ("FRANCE", "2.0 3.0"),
    "GE": ("GEORGIA", "3.0"),
    "GR": ("GREECE", "3.0"),
    "GT": ("GUATEMALA", "3.0"),
    "HK": ("HONG-KONG", "3.0"),
    "HR": ("CROATIA", "2.0 2.5 3.0"),
    "HU": ("HUNGARY", "2.5"),
    "IE": ("IRELAND", "3.0"),
    "IGO": ("INTERGOVERNMENTAL-ORGANI[SZ]ATIONS?", "3.0"),
    "IL": ("ISRAEL", "1.0 2.5"),
    "IN": ("INDIA", "2.5"),
    "IT": ("ITALY", "2.0 2.5 3.0"),
    "JP": ("JAPAN", "2.0 2.1"),
    "KR": ("SOUTH-KOREA|KOREA", "2.0"),
    "LU": ("LUXEMBOURG", "3.0"),
    "MK": ("NORTH-MACEDONIA|MACEDONIA", "2.5"),
    "MT": ("MALTA", "2.5"),
    "MX": ("MEXICO", "2.5"),
    "MY": ("MALAYSIA", "2.5"),
    "NL": ("NETHERLANDS", "1.0 2.0 2.5 3.0"),
    "NO": ("NORWAY", "3.0"),
    "NZ": ("NEW-ZEALAND", "3.0"),
    "PE": ("PERU", "2.5"),
    "PH": ("PHILIPPINES", "3.0"),
    "PL": ("POLAND", "2.0 2.5 3.0"),
    "PR": ("PUERTO-RICO", "3.0"),
    "PT": ("PORTUGAL", "2.5 3.0"),
    "RO": ("ROMANIA", "3.0"),
    "RS": ("SERBIA", "3.0"),
    "SCOTLAND": ("UK:-SCOTLAND", "2.5"),
    "SE": ("SWEDEN", "2.5"),
    "SG": ("SINGAPORE", "3.0"),
    "SI": ("SLOVENIA", "2.5"),
    "TH": ("THAILAND", "3.0"),
    "TW": ("TAIWAN", "2.0 2.5 3.0"),
    "UG": ("UGANDA", "3.0"),
    "UK": ("(?:UK:-)?ENGLAND-(?:AND|&)-WALES|UNITED-KINGDOM", "2.0"),
    "US": ("UNITED-STATES|USA", "3.0"),
    "VE": ("VENEZUELA", "3.0"),
    "VN": ("VIETNAM", "3.0"),
    "ZA": ("SOUTH-AFRICA", "2.0 2.5 3.0"),
}
_CC_VERSIONS = ("1.0", "2.0", "2.5", "3.0", "4.0")
_CC_COUNTRY = "|".join(f"{names}|{code}" for code, (names, _) in _CC_COUNTRIES.items())
_CC_BY_RE = re.compile(
    r"CC-?BY(?P<terms>(?:-?(?:NC|SA|ND))*)(?=$|V?\d|[^A-Z])(?:-?V?(?P<version>\d(?:\.\d)?))?"
)
# What may follow the terms and the version and says nothing about rights.
_CC_REST_RE = re.compile(
    r"(?:,-?\d\.\d){0,9}"
    r"(?:-(?:INTERNATIONAL|UNPORTED|GENERIC))?"
    rf"(?:-(?P<country>{_CC_COUNTRY})(?![A-Z]))?"
    r"(?:-(?:PUBLIC-)?LICEN[CS]E)?(?:-DEED)?(?:-\(REUSE-ALLOWED\))?"
    r"(?:-?\((?P<repeat>CC-?BY[^()]*)\))?[-.,;]{0,3}"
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
# follow, or a second choice: "MIT, see LICENSE", "MIT © Name", "MIT OR Commercial",
# "MIT + file LICENSE" (R packages).
_WHOLE = (
    r"(?:MIT(?:[/ -]?X11)?|"
    + "|".join(key for key in _SPDX_IDS if key.startswith(("MIT", "ISC")))
    + r")(?:[ -]LICEN[CS]ED?)?"
)
_SOFTWARE_RE = re.compile(
    rf"{_VERSIONED}|UNLICENSE(?!D)|MIT(?: NO ATTRIBUTION| EXPAT|/EXPAT)$"
    rf"|{_WHOLE}(?:\.?$| ?[,;(\[©]| OR | COPYRIGHT (?:©|\(C\)|\d{{4}})| ?\+ ?FILE LICEN[CS]E| ?/ ?(?:{_VERSIONED}|UNLICENSE(?!D)|{_WHOLE}(?![A-Z])))"
)
# "For commercial and non-commercial use" is no restriction.
_NONCOMMERCIAL_RE = re.compile(
    r"(?<!COMMERCIAL AND )(?<!COMMERCIAL OR )(?<!COMMERCIAL & )"
    r"\bNON?[ ‐‑–-]?COMMERCIAL\b(?! (?:AND|OR|&) COMMERCIAL)"
    r"|\bNOT FOR COMMERCIAL\b"
)
# A copyright notice at the end of the text: "©", then years. A name can be a
# condition ("© 2020 Uso Privado"), so it is not part of the notice.
_YEAR = r"\d{4}(?!\d)"
_NOTICE_RE = re.compile(
    r"[ ,;]{0,3}(?:\bcopyright(?: ?©| ?\(c\))?|©|\(c\))"
    rf"(?: ?{_YEAR}(?:(?:, ?| ?[-–] ?){_YEAR}){{0,4}})?\.?$",
    re.IGNORECASE,
)
# A software licence name with nothing after it but its version.
_BARE_RE = re.compile(
    rf"(?:{_WHOLE}|UNLICENSE|BSD-SOURCE-CODE|MPL-2\.0-NO-COPYLEFT-EXCEPTION|(?:[AL]?GPL|APACHE|BSD|MPL)"
    r"(?:[ ,-]{0,2}(?:VERSION|V?\d(?:\.\d)*\+?|CLAUSE|LICEN[CS]E|SOFTWARE|ONLY|OR[ -]LATER|PATENT|CLEAR)){0,6}"
    r"(?: WITH [\w.-]{0,40}EXCEPTION[\w.-]{0,9})?)\.?"
)
# "GPL-2.0 and later" and "for private and commercial use" name no second licence.
# Text after these words is a condition: "AND commercial use prohibited".
_AND_RE = re.compile(
    r" AND (?!(?:(?:ANY )?(?:LATER|NEWER|HIGHER|ABOVE|UP)(?: VERSIONS?)?|COMMERCIAL USE)(?:\.?$| AND | OR ))",
    re.IGNORECASE)
_OR_RE = re.compile(r" OR (?!(?:ANY )?LATER\b)", re.IGNORECASE)
_SPDX_VERSION_RE = re.compile(
    r"([AL]?GPL|APACHE|MPL)(?: (?:SOFTWARE )?LICEN[CS]E)?,?[ -]?(?:V|VERSION )?"
    r"(\d)(\.\d)?(?:(\+|[ -]OR[ -]LATER)|[ -](ONLY))?"
)


def _canonical(spdx: str) -> str:
    """Upper-case SPDX-like form of an identifier, a Creative Commons name or a
    Creative Commons link."""
    s = " ".join(spdx.split()).upper()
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


def _without_notice(s: str) -> str:
    """The text before "©" or "© 2020" at its end."""
    s = " ".join(s.split())
    notice = _NOTICE_RE.search(s)
    return s[:notice.start()] if notice else s


def _alternatives(s: str) -> list:
    """The parts of an SPDX expression: one list per side of OR, split at AND."""
    return [_AND_RE.split(side) for side in _OR_RE.split(" ".join(s.split()))]


def _adds_unknown(s: str) -> bool:
    """Whether "AND" ties the first licence to a part that is not open. In lower
    case, "and" can be prose ("© Smith and Jones"): it counts after a bare name."""
    s = " ".join(s.split())
    first = _alternatives(s)[0]
    return (len(first) > 1
            and (" AND " in s or bool(_BARE_RE.fullmatch(_software_text(first[0]))))
            and not all(License.from_spdx(part).is_open() for part in first))


def _is_software(s: str) -> bool:
    text = _software_text(s)
    return bool(_SOFTWARE_RE.match(text)) and not _NONCOMMERCIAL_RE.search(text) and not _adds_unknown(s)


def _software_text(spdx: str) -> str:
    """Upper-case form that keeps the spaces, so "Apache Records" and
    "Apache-2.0" stay apart."""
    return " ".join(spdx.upper().replace("_", "-").split())


def _spdx_link(text: str) -> str:
    """Link to the SPDX page, or "" when the text does not name one licence."""
    name = re.sub(r"(?:[ -]LICEN[CS]ED?)?\.?$", "", text)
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

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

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
                    or _is_software(self.identifier)
                    or License._first_alternative(self.identifier))

    @classmethod
    def _first_alternative(cls, s: str) -> "list[License]":
        """The licences on the first side of an SPDX expression, or [] when a
        part of the text is not an open licence."""
        sides = _alternatives(s)
        if len(sides) == 1 and len(sides[0]) == 1:
            return []
        licences = [[cls.from_spdx(part) for part in side] for side in sides]
        return licences[0] if all(lic.is_open() for side in licences for lic in side) else []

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
        both = cls._first_alternative(s)
        if both:
            # "OR" lets the user take the first side; "AND" adds the conditions up.
            return cls(
                identifier=s, name=s,
                attribution=any(lic.attribution for lic in both),
                share_alike=any(lic.share_alike for lic in both),
                commercial=all(lic.commercial for lic in both),
                derivatives=all(lic.derivatives for lic in both),
                is_public_domain=all(lic.is_public_domain for lic in both),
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
            upper = _canonical(_without_notice(s))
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
            if version == "1.0":
                path = path.replace("nc-nd", "nd-nc")
            country, versions = next(
                ((code, texts.split()) for code, (names, texts) in _CC_COUNTRIES.items()
                 if re.fullmatch(f"{names}|{code}", rest["country"] or "")), ("", _CC_VERSIONS))
            if version == "4.0":
                # The one version with no texts per country.
                country, versions = "", _CC_VERSIONS
            name = "Creative Commons " + " ".join(filter(None, (
                path.upper(), cc_by["version"], country)))
            url = f"https://creativecommons.org/licenses/{path}/{version}/"
            if country:
                url += f"{country.lower()}/"
            if version not in versions or {"ND", "SA"} <= terms:
                name, url = s, ""  # Creative Commons has no such text.
            return cls(
                identifier=s,
                name=name,
                url=s if _CC_LINK_RE.fullmatch(s.upper()) else url,
                attribution=True,
                share_alike="SA" in terms,
                commercial="NC" not in terms,
                derivatives="ND" not in terms,
            )
        # Permissive open-source licences (GPL family, MIT, BSD, Apache, MPL).
        # These are "open" per spec §7.2 even though they're not Creative Commons.
        text = _software_text(s)
        copyleft = text.startswith(("GPL", "LGPL", "AGPL"))
        if _is_software(s):
            return cls(
                identifier=s, name=upper,
                url=_spdx_link(text),
                attribution=True,
                # GPL / LGPL / AGPL are copyleft → share-alike-like.
                share_alike=copyleft,
                commercial=True, derivatives=True,
            )

        # Unknown — preserve the string, default to fully-restricted.
        return cls(
            identifier=s, name=s,
            attribution=True, share_alike=copyleft and bool(_SOFTWARE_RE.match(text)),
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
