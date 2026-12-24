"""Tests for `mediavocab.models.license` free-function predicates (spec §7.2)."""
import time

import pytest

from mediavocab.models.license import (
    License,
    allows_commercial,
    allows_derivatives,
    allows_share_alike,
    is_open,
    is_public_domain,
    requires_attribution,
)


# ---------------------------------------------------------------------------
# Creative Commons family
# ---------------------------------------------------------------------------

class TestCreativeCommons:
    def test_cc_by(self):
        s = "CC-BY-4.0"
        assert is_open(s)
        assert not is_public_domain(s)
        assert requires_attribution(s)
        assert allows_commercial(s)
        assert allows_derivatives(s)
        assert not allows_share_alike(s)

    def test_cc_by_sa(self):
        s = "CC-BY-SA-4.0"
        assert is_open(s)
        assert allows_share_alike(s)
        assert allows_commercial(s)

    def test_cc_by_nc(self):
        s = "CC-BY-NC-4.0"
        assert is_open(s)
        assert not allows_commercial(s)
        assert allows_derivatives(s)

    def test_cc_by_nd(self):
        s = "CC-BY-ND-4.0"
        assert is_open(s)
        assert allows_commercial(s)
        assert not allows_derivatives(s)

    def test_cc_by_nc_nd(self):
        s = "CC-BY-NC-ND-4.0"
        assert is_open(s)
        assert not allows_commercial(s)
        assert not allows_derivatives(s)
        assert not allows_share_alike(s)


# ---------------------------------------------------------------------------
# Public domain family
# ---------------------------------------------------------------------------

class TestPublicDomain:
    @pytest.mark.parametrize("s", ["CC0-1.0", "public_domain", "PDM"])
    def test_pd_open_and_attribution_free(self, s):
        assert is_open(s)
        assert is_public_domain(s)
        assert not requires_attribution(s)
        assert allows_commercial(s)
        assert allows_derivatives(s)


# ---------------------------------------------------------------------------
# Open-source permissive / copyleft
# ---------------------------------------------------------------------------

class TestOpenSource:
    @pytest.mark.parametrize("s", ["MIT", "BSD-3-Clause", "Apache-2.0", "MPL-2.0", "ISC"])
    def test_permissive_is_open(self, s):
        assert is_open(s), f"{s!r} should be open"
        assert not allows_share_alike(s)
        assert allows_commercial(s)
        assert allows_derivatives(s)

    @pytest.mark.parametrize("s", ["GPL-3.0-only", "LGPL-3.0-only", "AGPL-3.0-only"])
    def test_copyleft_is_share_alike(self, s):
        assert is_open(s)
        assert allows_share_alike(s)
        assert allows_commercial(s)


# ---------------------------------------------------------------------------
# Restrictive / unknown — conservative defaults
# ---------------------------------------------------------------------------

class TestRestrictive:
    @pytest.mark.parametrize("s", ["all_rights_reserved", "ARR", "proprietary", ""])
    def test_arr_is_closed(self, s):
        assert not is_open(s)
        assert not is_public_domain(s)
        assert not allows_commercial(s)
        assert not allows_derivatives(s)
        assert not allows_share_alike(s)

    def test_arr_conservatively_requires_attribution(self):
        """Unknown / restrictive defaults to most-restrictive (spec §7.2)."""
        assert requires_attribution("")
        assert requires_attribution("all_rights_reserved")
        assert requires_attribution("Some-Unknown-Licence-9.9")

    def test_unknown_is_closed(self):
        assert not is_open("Some-Unknown-Licence-9.9")
        assert not allows_commercial("Some-Unknown-Licence-9.9")


# ---------------------------------------------------------------------------
# Round-trip through the typed view
# ---------------------------------------------------------------------------

class TestRoundTrip:
    def test_from_spdx_preserves_identifier(self):
        lic = License.from_spdx("CC-BY-SA-4.0")
        assert lic.identifier == "CC-BY-SA-4.0"

    def test_unknown_preserves_string(self):
        lic = License.from_spdx("Some-Custom-Licence")
        assert lic.identifier == "Some-Custom-Licence"

    def test_empty_falls_back_to_arr(self):
        lic = License.from_spdx("")
        assert lic.identifier == "all_rights_reserved"


@pytest.mark.parametrize("licence", [
    "MIT", "Apache-2.0", "Apache 2.0", "apache2.0", "GPLv3", "GPL-3.0", "BSD",
    "BSD-3-Clause", "CC-BY-4.0", "CC BY-SA 4.0", "cc-by-sa-4.0", "CC0 1.0",
    "Creative Commons Attribution 4.0 International",
    "Creative Commons Attribution-ShareAlike 4.0 International",
    "Creative Commons Zero v1.0 Universal",
    "https://creativecommons.org/licenses/by/4.0/",
    "https://creativecommons.org/publicdomain/zero/1.0/",
    "public_domain",
])
def test_method_and_function_agree_that_it_is_open(licence):
    assert is_open(licence) is True
    assert License.from_spdx(licence).is_open() is True


@pytest.mark.parametrize("licence", [
    "CCTV all rights reserved", "all_rights_reserved", "proprietary", "",
    "Some-Unknown-Licence-9.9",
])
def test_method_and_function_agree_that_it_is_closed(licence):
    assert is_open(licence) is False
    assert License.from_spdx(licence).is_open() is False


@pytest.mark.parametrize("licence, url, commercial, derivatives, share_alike", [
    ("CC-BY-3.0", "https://creativecommons.org/licenses/by/3.0/", True, True, False),
    ("CC-BY-NC-SA-2.5", "https://creativecommons.org/licenses/by-nc-sa/2.5/", False, True, True),
    ("CC-BY-SA-3.0-DE", "https://creativecommons.org/licenses/by-sa/3.0/de/", True, True, True),
    ("Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International",
     "https://creativecommons.org/licenses/by-nc-nd/4.0/", False, False, False),
    ("https://creativecommons.org/licenses/by-nc/3.0/",
     "https://creativecommons.org/licenses/by-nc/3.0/", False, True, False),
])
def test_cc_terms_and_link(licence, url, commercial, derivatives, share_alike):
    lic = License.from_spdx(licence)
    assert (lic.url, lic.commercial, lic.derivatives, lic.share_alike) == (
        url, commercial, derivatives, share_alike)


@pytest.mark.parametrize("text", [
    "UNLICENSED", "Mit freundlicher Genehmigung des Verlags", "Mitchell Records 2020",
    "Mitsubishi all rights reserved", "ISCHIA Film", "Mit Copyright Vermerk, alle Rechte vorbehalten", "mit Copyright-Hinweis",
    "Mit Copyright by EMI", "Mit. Records", "ISC. Records", "MIT-ish custom", "MIT-style", "MIT with exceptions",
   
    "MIT freundlicher Genehmigung", "MIT-FREUNDLICHER", "MIT Records", "Apache Records", "Apache 207", "BSD Film GmbH",
])
def test_a_word_that_only_starts_like_a_licence_is_closed(text):
    lic = License.from_spdx(text)
    assert is_open(text) is False
    assert (lic.is_open(), lic.commercial, lic.derivatives, lic.name) == (
        False, False, False, text)


@pytest.mark.parametrize("licence", [
    "MIT", "mit", "MIT License", "MIT-License", "MIT Licence", "MIT-0", "MIT-CMU", "MIT License (MIT)",
    "MIT, see LICENSE", "MIT; see LICENSE", "MIT © Name", "MIT (c) 2020 Name", "MIT [1]",
    "MIT License © Name", "MIT License.", "MIT.", "MIT-licensed", "ISC-licensed",
    "MIT AND CC-BY-4.0", "MIT OR CC-BY-NC-4.0", "MIT OR Commercial",
    "MIT Copyright (c) 2020 X", "MIT Copyright 2020 X", "MIT Copyright © X", "MIT + file LICENSE", "BSD_3_clause + file LICENSE",
    "Apache 2.0, for commercial and non-commercial use", "ISC, see LICENSE", "ISC © Name",
    "MIT/X11", "MIT OR Apache-2.0", "MIT/Apache-2.0", "ISC", "ISC License",
    "Unlicense", "UNLICENSE", "Apache License 2.0", "Apache License, Version 2.0",
    "BSD 3-Clause", "BSD License", "GPL v2", "GPL-3.0-or-later", "MPL 2.0",
])
def test_software_licence_spellings_are_open(licence):
    lic = License.from_spdx(licence)
    assert is_open(licence) is True
    assert (lic.is_open(), lic.commercial, lic.derivatives) == (True, True, True)


# Terms: (commercial, derivatives, share_alike).
@pytest.mark.parametrize("licence, path, terms", [
    ("Creative Commons Attribution 3.0 France", "by/3.0/fr", (True, True, False)),
    ("Creative Commons Attribution 3.0 Netherlands", "by/3.0/nl", (True, True, False)),
    ("Creative Commons Attribution 3.0 Poland", "by/3.0/pl", (True, True, False)),
    ("Creative Commons Attribution 3.0 New Zealand", "by/3.0/nz", (True, True, False)),
    ("Creative Commons Attribution 2.0 England and Wales", "by/2.0/uk", (True, True, False)),
    ("Creative Commons Attribution-NonCommercial-ShareAlike 2.0 UK: England & Wales",
     "by-nc-sa/2.0/uk", (False, True, True)),
    ("CC BY 3.0 USA", "by/3.0/us", (True, True, False)),
    ("CC BY-NC 3.0 United States", "by-nc/3.0/us", (False, True, False)),
    ("CC BY-SA 3.0 Unported", "by-sa/3.0", (True, True, True)),
    ("CC BY-ND 3.0 IGO", "by-nd/3.0/igo", (True, False, False)),
    ("CC-BY-SA-3.0,2.5,2.0,1.0", "by-sa/3.0", (True, True, True)),
    ("Creative Commons Attribution 4.0 International License", "by/4.0", (True, True, False)),
    ("Creative Commons Attribution 4.0 International (CC BY 4.0)", "by/4.0", (True, True, False)),
    ("Creative Commons Attribution license (reuse allowed)", "by/4.0", (True, True, False)),
])
def test_a_country_or_version_adds_no_cc_term(licence, path, terms):
    lic = License.from_spdx(licence)
    assert lic.url == f"https://creativecommons.org/licenses/{path}/"
    assert (lic.commercial, lic.derivatives, lic.share_alike) == terms
    assert lic.is_open() is True


@pytest.mark.parametrize("licence, share_alike", [
    ("CC BY 4.0, no commercial use", False),
    ("CC-BY-4.0, no commercial use", False),
    ("CC BY 4.0 except the images", False),
    ("CC BY 4.0 / CC BY-NC 4.0", False),
    ("Creative Commons Attribution 4.0 International (CC BY-NC 4.0)", False),
    ("CC-BY-SA-4.0 with extra conditions", True),
])
def test_other_text_after_a_cc_licence_permits_nothing_more(licence, share_alike):
    lic = License.from_spdx(licence)
    assert (lic.commercial, lic.derivatives, lic.attribution) == (False, False, True)
    assert lic.share_alike is share_alike
    assert (lic.identifier, lic.name, lic.url) == (licence, licence, "")


@pytest.mark.parametrize("licence, terms", [
    ("CC BY 4.0 © 2020", (True, True, False)),
    ("CC BY 4.0 ©", (True, True, False)),
    ("CC-BY-4.0 (c) 2019, 2020", (True, True, False)),
    ("CC BY-NC 4.0, Copyright (c) 2019-2021.", (False, True, False)),
    ("CC-BY-SA-4.0 OR MIT", (True, True, True)),
    ("CC-BY-4.0 AND CC-BY-NC-4.0", (False, True, False)),
    ("MIT AND CC-BY-NC-SA-4.0", (False, True, True)),
])
def test_a_notice_or_a_second_licence_after_a_cc_licence(licence, terms):
    lic = License.from_spdx(licence)
    assert (lic.commercial, lic.derivatives, lic.share_alike) == terms
    assert (lic.identifier, lic.is_open()) == (licence, True)


@pytest.mark.parametrize("licence", [
    "CC BY 4.0 © Jane Doe, no commercial use", "CC BY 4.0 © JANE DOE NO COMMERCIAL USE",
    "CC BY 4.0 © Jane Doe. All Rights Reserved", "CC BY 4.0 AND no commercial use",
    "CC-BY-4.0 © Jane Doe, except the images",
    "CC-BY-4.0 © Jane Doe NC-ND", "CC-BY-4.0 © Jane Doe BY-NC", "CC-BY-4.0 © Jane Doe. NoDerivs",
    "CC-BY-4.0, Copyright Jane Doe, CC BY-NC", "CC-BY-4.0 © Jane Doe, Images Excluded",
    "CC-BY-4.0 © Jane Doe Research Purposes", "CC-BY-4.0 © Nur Privat", "CC-BY-4.0 © Keine Bearbeitung",
    "CC-BY-4.0 © 2020 Jane Doe NC-ND", "CC-BY-4.0 © 2020 Jane Doe BY-NC", "CC-BY-4.0 © 2020 Jane Doe. NoDerivs",
    "CC-BY-4.0, Copyright 2020 Jane Doe, CC BY-NC", "CC-BY-4.0 © 2020 Jane Doe, Images Excluded",
    "CC-BY-4.0 © 2020 Jane Doe Research Purposes", "CC-BY-4.0 © 2020 All Rights Reserved",
    "CC-BY-4.0 © 2020 Jane NonCommercial", "CC-BY-4.0 © 2020 Nur Privat",
    # A name has the shape of a condition.
    "CC-BY-4.0 © Jane Doe", "CC BY 4.0 © 2020 Jane Doe", "CC-BY-4.0 (c) 2020 X",
    "CC BY-NC 4.0, Copyright (c) 2019-2021 Mary Jane Doe, Inc.",
])
def test_a_condition_in_the_notice_permits_nothing(licence):
    lic = License.from_spdx(licence)
    assert (lic.commercial, lic.derivatives, lic.name) == (False, False, licence)


# Each has one to three words, as a name has.
RESTRICTIONS = """
All Rights Reserved|Personal Use Only|Evaluation Copy|Internal Use|Trial Version|Not For Resale|Sample Only|Educational Use
Todos Derechos Reservados|Uso Privado|Uso Personal|Sin Ánimo Lucro|Prohibida Su Reproducción|Solo Uso Educativo
Todos Direitos Reservados|Uso Pessoal|Uso Não Comercial|Proibida A Reprodução|Venda Proibida
Tous Droits Réservés|Usage Privé|Usage Non Commercial|Reproduction Interdite|Utilisation Personnelle|Vente Interdite
Nicht Kommerziell|Alle Rechte Vorbehalten|Nur Privat|Keine Bearbeitung|Privater Gebrauch|Vervielfältigung Verboten|Unverkäuflich
Tutti Diritti Riservati|Uso Privato|Vietata La Riproduzione|Uso Non Commerciale|Vietata La Vendita
Alle Rechten Voorbehouden|Niet Commercieel|Alleen Privégebruik|Geen Bewerkingen|Verboden Te Kopiëren
Wszelkie Prawa Zastrzeżone|Użytek Prywatny|Tylko Niekomercyjnie|Zakaz Kopiowania|Zakaz Sprzedaży
Alla Rättigheter Förbehållna|Privat Bruk|Ej Kommersiellt|Kopiering Förbjuden|Endast Privat Bruk
Alle Rettigheder Forbeholdt|Ikke Kommerciel|Kun Privat Brug|Kopiering Forbudt
Kaikki Oikeudet Pidätetään|Ei Kaupalliseen Käyttöön|Yksityiskäyttöön|Kopiointi Kielletty
Všechna Práva Vyhrazena|Nekomerční Použití|Pouze Osobní Užití|Kopírování Zakázáno
Tüm Hakları Saklıdır|Ticari Olmayan Kullanım|Kişisel Kullanım|Kopyalanması Yasaktır
Все Права Защищены|Некоммерческое Использование|Личное Использование|Копирование Запрещено|Только Для Ознакомления
Tots Drets Reservats|Ús Privat|Ús No Comercial|Prohibida La Reproducció|Venda Prohibida
""".strip().replace("\n", "|").split("|")


def test_the_table_has_78_restrictions():
    assert len(set(RESTRICTIONS)) == len(RESTRICTIONS) == 78


@pytest.mark.parametrize("restriction", RESTRICTIONS)
def test_a_restriction_after_the_copyright_sign_permits_nothing(restriction):
    for text in (restriction, restriction.upper()):
        for notice in ("©", "© 2020", "(c) 2019-2021", "Copyright 2020", ", Copyright (c) 2020,"):
            licence = f"CC-BY-4.0 {notice} {text}"
            lic = License.from_spdx(licence)
            assert (lic.commercial, lic.derivatives, lic.name) == (False, False, licence)
            assert lic.is_open() is True


@pytest.mark.parametrize("licence", [
    "MIT No Attribution", "MIT Expat", "MIT/Expat", "mit expat", "MIT Expat OR Apache-2.0", "MIT/Expat AND ISC"])
def test_an_official_name_of_mit_is_open(licence):
    lic = License.from_spdx(licence)
    assert (is_open(licence), lic.is_open(), lic.commercial, lic.derivatives) == (True, True, True, True)


@pytest.mark.parametrize("licence", [
    "MIT No Attribution Required Records", "MIT Expatriate Films", "MIT No Commercial Attribution",
    "MIT Expat with exceptions"])
def test_a_text_that_only_starts_with_an_official_name_is_closed(licence):
    assert (is_open(licence), License.from_spdx(licence).commercial) == (False, False)


SOFTWARE = ["GPL-3.0", "LGPL-2.1", "AGPL-3.0-only", "GPLv3", "GPL v2", "GPL-2.0 or later", "Apache-2.0",
            "Apache License, Version 2.0", "BSD", "BSD-3-Clause", "BSD 3-Clause License", "BSD-2-Clause-Patent", "MPL-2.0", "Unlicense",
            "Apache-2.0 WITH LLVM-exception", "GPL-2.0-only WITH Classpath-exception-2.0",
            "MIT", "MIT License", "ISC"]


@pytest.mark.parametrize("software", SOFTWARE)
def test_and_with_an_unknown_or_closed_part_is_closed(software):
    for part in ("proprietary", "all rights reserved", "(CC-BY-NC-4.0)", "Some-Unknown-9.9", "Commercial"):
        for licence in (f"{software} AND {part}", f"{software} and {part}", f"{software} AND ISC AND {part}"):
            lic = License.from_spdx(licence)
            assert (is_open(licence), lic.is_open(), lic.commercial, lic.derivatives, lic.name, lic.url) == (
                False, False, False, False, licence, "")
            assert lic.share_alike is ("GPL" in software)


def test_and_in_capitals_is_the_operator_also_after_a_notice():
    for licence in ("Apache-2.0 © 2020 Jane AND proprietary", "GPL-3.0, see COPYING AND proprietary",
                    "MIT © 2020 Jane AND proprietary", "GPL-2.0 or any later version AND proprietary"):
        assert (is_open(licence), License.from_spdx(licence).commercial) == (False, False)


@pytest.mark.parametrize("licence", [
    "GPL-3.0 and commercial use prohibited", "GPL-3.0 AND commercial use prohibited",
    "GPL-3.0 AND later proprietary", "Apache-2.0 AND later proprietary", "GPL-2.0 and any later version prohibited",
    "MIT AND GPL-3.0 AND commercial use prohibited", "GPL-2.0 AND later AND proprietary",
    "BSD-Source-Code and proprietary", "MPL-2.0-no-copyleft-exception and proprietary"])
def test_a_condition_after_and_is_closed(licence):
    lic = License.from_spdx(licence)
    assert (is_open(licence), lic.is_open(), lic.commercial, lic.derivatives) == (False, False, False, False)


@pytest.mark.parametrize("licence", [
    "GPL-3.0 and any later version", "GPL-2.0 and later.", "GPL-2.0 AND LATER AND MIT", "GPL-2.0 and up OR MIT",
    "GPL-2.0 and later", "GPL v2 and any later version", "GPL-2.0 or any later version", "LGPL-2.1 AND LATER", "GPL-2.0 and newer",
    "Apache 2.0, for commercial and non-commercial use", "Apache-2.0 for commercial and non-commercial use",
    "GPL-3.0 for private and commercial use", "Apache-2.0 © Smith and Jones", "Apache-2.0, see LICENSE and NOTICE",
    "MIT © Smith and Jones", "Apache-2.0 AND MIT", "GPL-3.0 AND Apache-2.0 AND BSD-3-Clause",
    "GPL-2.0-only WITH Classpath-exception-2.0 AND MIT", "GPL-3.0 OR proprietary",
    "GPL-3.0 OR Apache-2.0 AND proprietary"])
def test_an_and_that_adds_no_unknown_licence_stays_open(licence):
    lic = License.from_spdx(licence)
    assert (is_open(licence), lic.is_open(), lic.commercial, lic.derivatives) == (True, True, True, True)


@pytest.mark.parametrize("licence, share_alike", [
    ("MIT, no commercial use", False), ("Apache 2.0, non-commercial use only", False),
    ("Apache-2.0 noncommercial", False), ("GPLv3 non-commercial", True),
    ("MIT and non commercial", False),
    ("MIT, not for commercial use", False), ("MIT or no commercial use", False),
    ("MIT Copyright (c) 2020 X, non-commercial", False),
])
def test_a_software_licence_for_non_commercial_use_is_closed(licence, share_alike):
    lic = License.from_spdx(licence)
    assert (is_open(licence), lic.is_open(), lic.commercial, lic.derivatives) == (
        False, False, False, False)
    assert (lic.share_alike, lic.name, lic.url) == (share_alike, licence, "")


# The texts per country: github.com/creativecommons/cc-legal-tools-data, docs/licenses.
@pytest.mark.parametrize("licence, url", [
    ("CC BY 2.0 UK", "https://creativecommons.org/licenses/by/2.0/uk/"),
    ("CC BY 2.1 Japan", "https://creativecommons.org/licenses/by/2.1/jp/"),
    ("CC BY 2.5 Denmark", "https://creativecommons.org/licenses/by/2.5/dk/"),
    ("CC BY 2.5 Sweden", "https://creativecommons.org/licenses/by/2.5/se/"),
    ("CC BY-NC-ND 1.0", "https://creativecommons.org/licenses/by-nd-nc/1.0/"),
    # No such text exists.
    ("CC BY 3.0 UK", ""), ("CC BY 3.0 Japan", ""), ("CC BY 3.0 Denmark", ""),
    ("CC-BY-3.0-SE", ""), ("CC BY 2.1", ""), ("CC-BY-ND-SA-4.0", ""),
])
def test_cc_link_exists(licence, url):
    lic = License.from_spdx(licence)
    assert lic.url == url
    assert lic.name == licence or url
    assert lic.commercial is ("NC" not in licence)


@pytest.mark.parametrize("licence", [
    "MIT" + " " * 50_000 + "x", "CC BY 4.0" + " " * 50_000 + "x", "CC BY 4.0" + ", " * 50_000 + "x",
    "CC BY 4.0" + "," * 50_000 + "x", "CC BY 4.0" + ",4.0" * 50_000 + "x", "MIT" + "\n\t" * 50_000 + "OR x",
    "CC BY 4.0 © 2020" + " Jane" * 50_000, "CC BY 4.0 ©" + " 2020" * 50_000,
    "GPL-3.0" + " OR LATER" * 50_000 + " and x", "GPL" + " 2" * 50_000 + " and x", "GPL-3.0" + " AND x" * 5_000,
], ids=range(11))
def test_a_long_text_is_read_in_linear_time(licence):
    start = time.perf_counter()
    License.from_spdx(licence).is_open()
    assert time.perf_counter() - start < 2
