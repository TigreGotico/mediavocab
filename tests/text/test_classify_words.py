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
    ("Burzum - Filosofem FULL ALBUM", None),
    ("Metallica - Ride the Lightning - Full Album", MediaType.MUSIC),
    ("Metallica - Ride the Lightning | Full Album", MediaType.MUSIC),
    ("Alkhemia - Häxen (Full Album Premiere)", MediaType.MUSIC),
    ("OVEN - White Casket (2026) (New Full Album)", MediaType.MUSIC),
    ("Mithotyn - In the Sign of the Ravens (Full Album | Remastered)", MediaType.MUSIC),
    ("Black Sabbath - Paranoid (Full Album HQ)", MediaType.MUSIC),
    ("Pink Floyd - The Dark Side Of The Moon [2023 Remaster] {Full Album}", MediaType.MUSIC),
    ("Black Sabbath - Master of Reality (full album) 1971 HD", MediaType.MUSIC),
    ("Cher - Cover Me (Full Album)", MediaType.MUSIC),
    ("Deep Purple - Made in Japan (Full Album)", MediaType.MUSIC),
    ("X - How I Made My First Full Album", None),
    ("Vlog 12 - Making a Full Album", None),
    ("Drum Cover - Metallica Full Album", None),
    ("Abbey Road (Full Album) Review", None),
    ("How to Play Nevermind (Full Album)", None),
    ("Nevermind (Full Album) Drum Tabs", None),
    ("Nirvana Nevermind [Full Album] Guitar Cover", None),
    ("Reviewing my shelf - (Full Album) first listen", None),
    ("How to Write Songs (Lyrics)", None),
    ("How I Recorded My First Full Album", None),
    ("Full Album Breakdown: Abbey Road", None),
    ("Pink Floyd Full Album Vinyl Unboxing", None),
    ("Dune - Full Audiobook (Full Album)", MediaType.AUDIOBOOK),
    ("Bill Burr Stand Up Special [Full Album]", MediaType.MOVIE),
    ("Queen Live Concert [Full Album]", MediaType.MOVIE),
    ("Dark S01E02 [Full Album]", MediaType.EPISODIC_SERIES),
    ("95.5 FM [Full Album]", MediaType.RADIO),
    ("Adele - Hello (Lyrics)", MediaType.MUSIC_VIDEO),
    ("Adele - Hello [Lyrics]", MediaType.MUSIC_VIDEO),
    ("Music and Lyrics", None),
    ("Abbey Road Full Album Review", None),
])
def test_an_album_and_a_lyrics_upload(title, medium):
    assert classify_video(title, length=200 if medium is MediaType.MUSIC_VIDEO else 0).media_type is medium


@pytest.mark.parametrize("title, description", [
    ("Oppenheimer | Trailer Deutsch", "Die Reaktion der Welt auf die Bombe"),
    ("Rammstein - Deutschland (Official Video)", "Die Reaktion der Fans war gewaltig"),
    ("Tatort S01E02", "Eine Reaktion mit Folgen"),
    ("Dune Trailer", "The reaction of the world was huge"),
    ("Dune Trailer", "La reacción al tráiler fue enorme"),
])
def test_a_description_does_not_make_a_reaction(title, description):
    assert classify_video(title, description).content_form is not ContentForm.REACTION


@pytest.mark.parametrize("title, lang, form", [
    ("Die Reaktion der Welt auf die Bombe", "de-de", "primary"),
    ("Die Reaktion | Official Trailer", None, "trailer"),
    ("Dune Trailer Deutsch Reaktion", "de-de", "reaction"),
    ("Meine Reaktion auf den Dune Trailer", "de-de", "reaction"),
    ("Min reaktion på Dune", "da-dk", "reaction"),
    ("Dune - første reaktion", None, "reaction"),
    ("Reacción al tráiler de Dune", None, "reaction"),
    ("Reação ao trailer de Duna", None, "reaction"),
])
def test_a_reaction_in_the_title(title, lang, form):
    assert classify_video(title, lang=lang).content_form is ContentForm(form)


@pytest.mark.parametrize("title", [
    "Ministeren svarer på kritik",
    "Politikere reagerer på valget",
    "Første visning af lejligheden",
    "Minister responds to critics",
])
def test_an_everyday_word_is_no_reaction(title):
    assert classify_video(title).content_form is ContentForm.PRIMARY


@pytest.mark.parametrize("title, lang", [
    ("Reagerer på Dune traileren", None),
    ("Dune Trailer første visning", None),
    ("Ministeren svarer på kritik", "da-dk"),
])
def test_a_danish_reaction(title, lang):
    assert classify_video(title, lang=lang).content_form is ContentForm.REACTION


@pytest.mark.parametrize("title", ["Communication Breakdown (Lyrics)", "Cover Me (Lyrics)",
                                   "Diana Ross - Chain Reaction (Lyrics)", "How I Got Over (Lyrics)"])
def test_a_song_with_a_word_of_talk_in_its_name(title):
    assert classify_video(title).media_type is MediaType.MUSIC_VIDEO


def test_a_second_channel_is_no_television_channel():
    assert classify_video("SECOND CHANNEL", is_live=True).confidence == 0.5
