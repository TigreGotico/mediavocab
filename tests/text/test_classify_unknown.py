"""classify_video says when it does not know."""
import pytest

from mediavocab import MediaType, classify_video
from mediavocab.taxonomy import ContentForm


@pytest.mark.parametrize("title", [
    "Ape", "Some video", "TV Costa Brava",
    "The Imitation Game", "Radio Ga Ga", "FM 2024", "Mass at ten am",
])
def test_no_evidence_gives_no_media_type(title):
    result = classify_video(title)
    assert (result.media_type, result.confidence) == (None, 0.0)
    assert result.content_form is ContentForm.PRIMARY


@pytest.mark.parametrize("length, expected", [(300, MediaType.SHORT_FILM), (7200, MediaType.MOVIE)])
def test_a_length_is_evidence(length, expected):
    assert classify_video("Ape", length=length).media_type is expected


@pytest.mark.parametrize("title", [
    "Quand l'histoire fait dates, Saison 1", "Der Bergdoktor, Staffel 17",
    "La casa de papel Temporada 2", "He-Man 1ª Temporada", "Tatort 2. Staffel",
    "The Bear Season 2 Episode 6",
])
@pytest.mark.parametrize("lang", [None, "en-us", "pt-pt", "de-de"])
def test_season_words_of_all_locales(title, lang):
    assert classify_video(title, lang=lang).media_type is MediaType.EPISODIC_SERIES


@pytest.mark.parametrize("title", [
    "Dark Folge 3", "Rick y Morty capítulo 7", "Os Maias episódio 4",
    "Dix pour cent - épisode 6", "Merlí episodio 9",
])
def test_an_instalment_number_names_no_medium(title):
    assert classify_video(title).media_type is None


@pytest.mark.parametrize("title", [
    "Bundesliga Saison 2023/24", "Real Madrid Temporada 2022", "Ligue 1 Saison 23/24",
    "Orchestra Season 2024",
])
def test_a_year_is_no_season_number(title):
    assert classify_video(title).media_type is None


@pytest.mark.parametrize("title", [
    "Fim de temporada", "La mejor temporada de mi vida", "Die Staffel", "La saison des pluies",
])
def test_a_season_word_without_a_number_is_no_evidence(title):
    assert classify_video(title).media_type is None


@pytest.mark.parametrize("title", [
    "Geostorm (2017) - Flooding Dubai | Movieclips",
    "Krampus Castle Battle | RED ONE (2024) Movie CLIP 4K",
    "Best Movie Clips of the Year",
])
def test_a_movie_clip_is_an_excerpt(title):
    assert classify_video(title).content_form is ContentForm.EXCERPT


def test_a_trailer_of_movieclips_is_a_trailer():
    title = "Dune Official Trailer | Movieclips Trailers"
    assert classify_video(title).content_form is ContentForm.TRAILER


@pytest.mark.parametrize("title", [
    "Trailer Park Boys S01E01", "Severance S01E01",
])
def test_an_episode_of_a_series(title):
    result = classify_video(title)
    assert (result.media_type, result.content_form) == (MediaType.EPISODIC_SERIES, ContentForm.PRIMARY)


@pytest.mark.parametrize("title", [
    "Trailer Park Boys S01E01 Official Trailer", "Severance S01E01 Trailer",
    "Trailer: Severance S01E01", "Severance Season 2 Trailer", "Teaser - Dark 1x01",
    "Trailer La Casa de Papel Temporada 5", "The Boys Teaser Season 4",
])
def test_a_trailer_of_an_episode_is_a_trailer(title):
    assert classify_video(title).content_form is ContentForm.TRAILER


@pytest.mark.parametrize("title", ["Mass at ten am", "Sunday service at nine AM"])
def test_a_time_in_words_is_not_a_radio_station(title):
    assert classify_video(title, is_live=True).media_type is MediaType.TV


@pytest.mark.parametrize("title", [
    "Web Rádio Saudade", "Rádio Renascença 103,4", "Sucesso FM 88,3", "Radio FG 98.2 FM", "La Ke Buena 92.9 FM",
    "FM 104.9 Mexico",
])
def test_a_name_that_says_radio(title):
    assert classify_video(title).media_type is MediaType.RADIO


@pytest.mark.parametrize("title", ["FM 24 career mode", "Fullmetal Alchemist FM", "Classic FM Calm"])
def test_fm_without_a_station_frequency_is_no_evidence(title):
    assert classify_video(title).media_type is not MediaType.RADIO


@pytest.mark.parametrize("title", ["Coldplay at Glastonbury", "Lofi beats to study to"])
def test_a_live_stream_with_no_other_evidence_is_a_weak_guess(title):
    result = classify_video(title, is_live=True)
    assert result.media_type is MediaType.TV
    assert result.confidence < 0.65


@pytest.mark.parametrize("title", ["WXYZ AM", "Newstalk 1010 AM", "XEW-AM"])
def test_an_am_station_name_needs_no_live_flag(title):
    assert classify_video(title).media_type is MediaType.RADIO


def test_a_radio_name_in_a_live_stream():
    assert classify_video("Rádio Comercial", is_live=True).media_type is MediaType.RADIO


@pytest.mark.parametrize("title", ["Rádio Táxi - Eva", "I Woke Up at 430 AM"])
def test_a_song_or_a_time_is_no_station(title):
    assert classify_video(title).media_type is None


@pytest.mark.parametrize("title", ["TV Costa Brava", "Canal 5 Creativo", "Televisión de Galicia",
                                   "The Needham Channel", "Canal+ Kids"])
def test_a_live_stream_with_a_tv_word_is_a_channel(title):
    result = classify_video(title, is_live=True)
    assert (result.media_type, result.confidence) == (MediaType.TV, 0.70)
