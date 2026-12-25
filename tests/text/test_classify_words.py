"""A channel, trailer or reaction word that means something else."""
import pytest

from mediavocab import classify_video
from mediavocab.taxonomy import ContentForm, MediaType


@pytest.mark.parametrize("title, confidence", [
    ("THE WEATHER CHANNEL LIVE", 0.7),
    ("weather channel live stream", 0.7),
    ("The Weather Channel", 0.7),
    ("Welcome To My Gaming Channel", 0.5),
    ("English Channel swim live", 0.5),
    ("MY GAMING CHANNEL", 0.5),
    ("subscribe to the channel", 0.5),
])
def test_a_live_channel(title, confidence):
    result = classify_video(title, is_live=True)
    assert (result.media_type, result.confidence) == (MediaType.TV, confidence)


@pytest.mark.parametrize("title, form", [
    ("Cómo enganchar un tráiler de carga", "primary"),
    ("Horse trailer loading tips", "primary"),
    ("War Horse Trailer", "trailer"),
    ("Avance de temporada: Élite Temporada 6", "trailer"),
    ("Réaction à la bande-annonce de Lupin", "reaction"),
    ("Réaction en chaîne - bande-annonce", "trailer"),
    ("Chain Reaction (1996) Full Movie", "primary"),
    ("Dune Trailer Reaktion", "reaction"),
])
def test_the_content_form(title, form):
    assert classify_video(title).content_form is ContentForm(form)


@pytest.mark.parametrize("title, medium", [
    ("Metallica - Master of Puppets (Full Album)", MediaType.MUSIC),
    ("Adele - Hello (Lyrics)", MediaType.MUSIC_VIDEO),
    ("Adele - Hello [Lyrics]", MediaType.MUSIC_VIDEO),
    ("Music and Lyrics", None),
    ("Abbey Road Full Album Review", None),
])
def test_an_album_and_a_lyrics_upload(title, medium):
    assert classify_video(title, length=200 if medium is MediaType.MUSIC_VIDEO else 0).media_type is medium
