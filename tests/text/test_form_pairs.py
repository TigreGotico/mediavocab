"""Labelled pairs for the rules of a year, an artist and a subtitle: "S" is one
work, "D" is two (spec: §6.5)."""
import pytest

from mediavocab import Signals, compare_signals


def t(rule, label, medium, a, b, **both):
    return rule, label, medium, {"title": a, **both}, {"title": b, **both}
def art(label, a, b, title="Symphony of Sorrowful Songs", medium="music"):
    return "artist", label, medium, {"title": title, "artist": a}, {"title": title, "artist": b}
P = [
 # a year at the end of a title
 t("year", "S", "movie", "Eurovision Song Contest Final 1974", "Eurovision Song Contest Final 74"),
 t("year", "S", "movie", "Glastonbury Fayre 1971", "Glastonbury Fayre"),
 t("year", "S", "book", "The World Almanac and Book of Facts 2009", "World Almanac and Book of Facts 2009"),
 t("year", "D", "book", "The World Almanac and Book of Facts 2009", "The World Almanac and Book of Facts 2010"),
 t("year", "S", "music", "Live at the Royal Albert Hall 1969", "Live At The Royal Albert Hall, 1969"),
 t("year", "D", "music", "Live at the Royal Albert Hall 1969", "Live at the Royal Albert Hall 1970"),
 t("year", "S", "movie", "Summer of Sixty Nine: Woodstock 1969", "Summer of Sixty Nine - Woodstock 1969"),
 t("year", "S", "music", "Now That's What I Call Christmas 2012", "Now That's What I Call Christmas! 2012"),
 t("year", "S", "movie", "The Royal Variety Performance 1999", "Royal Variety Performance 1999"),
 t("year", "S", "movie", "Miss Universe Pageant 1993", "Miss Universe Pageant, 1993"),
 t("year", "S", "book", "Michelin Guide France 2015", "Michelin Guide: France 2015"),
 t("year", "D", "movie", "Miss Universe Pageant 1993", "Miss Universe Pageant 1994"),
 # artists
 art("S", "Martin Luther King Jr.", "Dr. Martin Luther King Jr."),
 art("S", "City of Birmingham Symphony Orchestra", "The City of Birmingham Symphony Orchestra"),
 art("S", "Bob Marley & The Wailers", "Bob Marley and the Wailers"),
 art("S", "Royal Philharmonic Orchestra", "Royal Philharmonic Orchestra London"),
 art("S", "Academy of St Martin in the Fields", "Academy of St. Martin-in-the-Fields"),
 art("S", "Harry Connick Jr", "Harry Connick, Jr."),
 art("S", "Sammy Davis Jr.", "Sammy Davis Junior"),
 art("S", "Hank Williams", "Hank Williams Sr."),
 art("D", "Hank Williams", "Hank Williams Jr."),
 art("S", "Florence + The Machine", "Florence and the Machine"),
 art("S", "Nick Cave & The Bad Seeds", "Nick Cave and The Bad Seeds"),
 art("S", "Earth, Wind & Fire", "Earth Wind and Fire"),
 art("S", "Guns N' Roses", "Guns N Roses"),
 art("S", "Christopher Hogwood", "Christopher Hogwood CBE"),
 art("D", "The Alan Parsons Project", "Alan Parsons"),
 # a subtitle on one side of a book, and a release tail of music
 t("subtitle", "S", "book", "The Amazing Adventures of Kavalier and Clay", "The Amazing Adventures of Kavalier and Clay: A Novel"),
 t("subtitle", "S", "book", "The Curious Incident of the Dog in the Night-Time", "The Curious Incident of the Dog in the Night-Time: A Novel"),
 t("subtitle", "S", "book", "One Hundred Years of Solitude", "One Hundred Years of Solitude: A Novel", artist="Gabriel García Márquez"),
 t("subtitle", "S", "music", "Everything Everywhere All at Once", "Everything Everywhere All at Once - EP", artist="Son Lux"),
 t("subtitle", "S", "music", "I Want to Dance with Somebody Who Loves Me", "I Want to Dance with Somebody Who Loves Me - Single", artist="Whitney Houston", year=1987),
 t("subtitle", "S", "music", "Sgt. Pepper's Lonely Hearts Club Band", "Sgt. Pepper's Lonely Hearts Club Band - Remastered", artist="The Beatles"),
 t("subtitle", "S", "music", "Is This the Way to Amarillo", "Is This the Way to Amarillo - Live", artist="Tony Christie"),
 t("subtitle", "S", "music", "The Rise and Fall of Ziggy Stardust and the Spiders from Mars", "The Rise and Fall of Ziggy Stardust and the Spiders from Mars - 2012 Remaster", artist="David Bowie", year=1972),
 t("subtitle", "S", "book", "Sapiens", "Sapiens: A Brief History of Humankind", artist="Yuval Noah Harari", year=2014),
 t("subtitle", "S", "book", "The Hitchhiker's Guide to the Galaxy", "The Hitchhiker's Guide to the Galaxy - TB"),
 t("subtitle", "D", "book", "The Cambridge History of the British Empire", "The Cambridge History of the British Empire: India"),
 t("subtitle", "D", "book", "The Chronicles of Thomas Covenant the Unbeliever", "The Chronicles of Thomas Covenant the Unbeliever: Gilden-Fire"),
 t("subtitle", "D", "music", "The Lord of the Rings the Fellowship of the Ring", "The Lord of the Rings the Fellowship of the Ring: Rarities", artist="Howard Shore"),
]

# Pairs that the rules get wrong, with the reason.
STAYS_WRONG = {
    ("Glastonbury Fayre 1971", "Glastonbury Fayre"): "a year on one side only lowers the ratio",
    ("Royal Philharmonic Orchestra", "Royal Philharmonic Orchestra London"): "a part of a name is another artist",
    ("Sammy Davis Jr.", "Sammy Davis Junior"): "no rule reads \"junior\" as \"jr\"",
    ("Hank Williams", "Hank Williams Sr."): "a part of a name is another artist",
    ("Earth, Wind & Fire", "Earth Wind and Fire"): "one side splits into other names",
    ("The Amazing Adventures of Kavalier and Clay",
     "The Amazing Adventures of Kavalier and Clay: A Novel"): "the tail lowers the ratio",
    ("One Hundred Years of Solitude", "One Hundred Years of Solitude: A Novel"): "the tail lowers the ratio",
    ("Sgt. Pepper's Lonely Hearts Club Band",
     "Sgt. Pepper's Lonely Hearts Club Band - Remastered"): "the tail lowers the ratio",
    ("Is This the Way to Amarillo", "Is This the Way to Amarillo - Live"): "the tail lowers the ratio",
    ("The Rise and Fall of Ziggy Stardust and the Spiders from Mars",
     "The Rise and Fall of Ziggy Stardust and the Spiders from Mars - 2012 Remaster"): "the tail lowers the ratio",
}


@pytest.mark.parametrize("rule,label,medium,a,b", P)
def test_form_pair(rule, label, medium, a, b):
    x, y = Signals(medium=medium, **a), Signals(medium=medium, **b)
    conflicts = compare_signals(x, y)
    assert bool(conflicts) == bool(compare_signals(y, x))
    key = (a["artist"], b["artist"]) if rule == "artist" else (a["title"], b["title"])
    assert (not conflicts) is ((label == "S") != (key in STAYS_WRONG))
