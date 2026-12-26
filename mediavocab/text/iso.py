"""ISO 639 and ISO 3166 codes."""
from __future__ import annotations

import logging
import re
import unicodedata
from functools import lru_cache

from mediavocab.text._iso_data import (
    LANGUAGES_639_1,
    LANG_3_TO_1,
    COUNTRIES_3166_1,
    LANGUAGE_NAME_TO_CODE,
    COUNTRY_NAME_TO_CODE,
    COUNTRY_KEYS,
)

_LOG = logging.getLogger(__name__)
# The ISO 639-2 codes of the languages that have no ISO 639-1 code, from iso_639-2.json of iso-codes 4.20.1
# (https://salsa.debian.org/iso-codes-team/iso-codes). The codes qaa to qtz, reserved for local use, are a range.
# The hashes do not read this table.
_ONLY_639_2 = frozenset("""
    ace ach ada ady afa afh ain akk ale alg alt ang anp apa arc arn arp art arw ast ath aus awa bad bai bal ban bas
    bat bej bem ber bho bih bik bin bla bnt bra btk bua bug byn cad cai car cau ceb cel chb chg chk chm chn cho chp
    chr chy cmc cnr cop cpe cpf cpp crh crp csb cus dak dar day del den dgr din doi dra dsb dua dum dyu efi egy eka
    elx enm ewo fan fat fil fiu fon frm fro frr frs fur gaa gay gba gem gez gil gmh goh gon gor got grb grc gsw gwi
    hai haw hil him hit hmn hsb hup iba ijo ilo inc ine inh ira iro jbo jpr jrb kaa kab kac kam kar kaw kbd kha khi
    kho kmb kok kos kpe krc krl kro kru kum kut lad lah lam lez lol loz lua lui lun luo lus mad mag mai mak man map
    mas mdf mdr men mga mic min mis mkh mnc mni mno moh mos mul mun mus mwl mwr myn myv nah nai nap nds new nia nic
    niu nog non nqo nso nub nwc nym nyn nyo nzi osa ota oto paa pag pal pam pap pau peo phi phn pon pra pro raj rap
    rar roa rom rup sad sah sai sal sam sas sat scn sco sel sem sga sgn shn sid sio sit sla sma smi smj smn sms snk
    sog son srn srr ssa suk sus sux syc syr tai tem ter tet tig tiv tkl tlh tli tmh tog tpi tsi tum tup tut tvl tyv
    udm uga umb und vai vot wak wal war was wen xal yao yap ypk zap zbl zen zgh znd zun zxx zza
""".split())
_LOCAL_639_2 = re.compile("q[a-t][a-z]")
# States that no longer exist. A value that names one stays as written.
_FORMER_COUNTRIES = frozenset({
    "an", "bu", "cs", "dd", "su", "tp", "yd", "yu", "zr",
    # The alpha-3 codes of ISO 3166-3, without ATF, which is a current code too.
    "afi", "ant", "atb", "atn", "bur", "bys", "csk", "cte", "ddr", "dhy", "fxx", "gel", "hvo",
    "jtn", "mid", "nhb", "ntz", "pci", "pcz", "pus", "rho", "scg", "skm", "sun", "tmp", "vdr",
    "wak", "ymd", "yug", "zar",
    "gdr", "ussr", "soviet union",
    "yugoslavia", "socialist federal republic of yugoslavia", "czechoslovakia",
    "east germany", "german democratic republic", "german democratic republic (gdr)",
    "west germany", "serbia and montenegro", "netherlands antilles", "zaire",
    "upper volta", "rhodesia", "south vietnam",
})
# What a model reads besides COUNTRY_KEYS. Kosovo has no ISO 3166-1 code; XK is
# the user-assigned code in common use.
_MORE_COUNTRIES = {
    "kosovo": "XK", "xk": "XK", "xkx": "XK",
    "england": "GB", "scotland": "GB", "wales": "GB", "northern ireland": "GB",
    "britain": "GB",
    # MusicBrainz codes of former states, read as their names.
    "xc": "Czechoslovakia", "xg": "East Germany",
}


@lru_cache(maxsize=1024)
def country_or_empty(value: str) -> str:
    """The code of the country that ``value`` names, else ``""`` and a warning."""
    key = unicodedata.normalize("NFC", value.strip().lower())
    if key.upper() in COUNTRIES_3166_1:
        return key.upper()
    code = COUNTRY_KEYS.get(key) or _MORE_COUNTRIES.get(key)
    if code:
        return code
    if key in _FORMER_COUNTRIES:
        return value
    if key:
        _LOG.warning("%r is not a country: left empty", value)
    return ""


def validate_language(code: str) -> str:
    """The ISO 639-1 code of an ISO 639-1 or 639-2 code, in lower case, or the 639-2 code
    of a language that has none. Raises ValueError for all other values.
    """
    if not code:
        raise ValueError("empty language code")
    c = code.strip().lower()
    if c in LANGUAGES_639_1:
        return c
    if c in LANG_3_TO_1:
        return LANG_3_TO_1[c]
    if c in _ONLY_639_2 or _LOCAL_639_2.fullmatch(c):
        return c
    raise ValueError(f"unknown ISO 639 language code: {code!r}")


def validate_country(code: str) -> str:
    """Validate ISO 3166-1 alpha-2. Returns normalised uppercase code."""
    if not code:
        raise ValueError("empty country code")
    c = code.strip().upper()
    if c in COUNTRIES_3166_1:
        return c
    raise ValueError(f"unknown ISO 3166-1 alpha-2 country code: {code!r}")


def normalize_language(v: str) -> str:
    """Accept full language name, 2-letter, or 3-letter code; return 639-1."""
    if not v:
        raise ValueError("empty language input")
    # NFC: the table keys hold composed accents ("Bokmål").
    s = unicodedata.normalize("NFC", v.strip().lower())
    if s in LANGUAGES_639_1:
        return s
    if s in LANG_3_TO_1:
        return LANG_3_TO_1[s]
    if s in LANGUAGE_NAME_TO_CODE:
        return LANGUAGE_NAME_TO_CODE[s]
    raise ValueError(f"unrecognised language: {v!r}")


def normalize_country(v: str) -> str:
    """Accept full country name or alpha-2 code; return uppercase alpha-2."""
    if not v:
        raise ValueError("empty country input")
    s = v.strip()
    if len(s) == 2 and s.upper() in COUNTRIES_3166_1:
        return s.upper()
    if s.lower() in COUNTRY_NAME_TO_CODE:
        return COUNTRY_NAME_TO_CODE[s.lower()]
    raise ValueError(f"unrecognised country: {v!r}")
