"""Trailer words of all locales, and words that name no channel or station."""
import pytest

from mediavocab import MediaType, classify_video
from mediavocab.taxonomy import ContentForm


@pytest.mark.parametrize("title", [
    "Élite Temporada 8 Tráiler oficial", "Lupin Saison 3 Bande-annonce",
    "Bande annonce - Engrenages saison 8", "Narcos México - Temporada 3 - Avance oficial",
    "Avance Temporada 3", "Élite Temporada 8 - Avance",
])
@pytest.mark.parametrize("lang", [None, "en-us", "de-de"])
def test_a_trailer_of_a_series_in_any_language(title, lang):
    result = classify_video(title, lang=lang)
    assert (result.media_type, result.content_form) == (MediaType.EPISODIC_SERIES, ContentForm.TRAILER)


@pytest.mark.parametrize("title", [
    "El gran avance de la medicina", "Avance científico - Temporada 2",
])
def test_avance_alone_is_a_plain_word(title):
    assert classify_video(title).content_form is ContentForm.PRIMARY


@pytest.mark.parametrize("title", [
    "My channel's first live stream!", "Welcome to my Channel", "Our Channel is live",
    "Subscribe to the channel",
])
def test_channel_alone_is_no_tv_word(title):
    assert classify_video(title, is_live=True).confidence == 0.5


@pytest.mark.parametrize("title", [
    "Weather Channel", "The History Channel", "Star Channel Latin America", "Channel 4",
])
def test_a_named_or_numbered_channel(title):
    result = classify_video(title, is_live=True)
    assert (result.media_type, result.confidence) == (MediaType.TV, 0.70)


@pytest.mark.parametrize("title", [
    "RPM - Rádio Pirata Ao Vivo (Álbum Completo)", "Rádio Pirata Ao Vivo - show",
    "Rádio Táxi Ao Vivo DVD",
])
def test_ao_vivo_of_a_record_is_no_station(title):
    assert classify_video(title).media_type is None


@pytest.mark.parametrize("title", ["Rádio Comercial ao vivo", "Rádio Show FM"])
def test_a_station_keeps_its_answer(title):
    assert classify_video(title).media_type is MediaType.RADIO
