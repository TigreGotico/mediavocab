"""An empty external ID never wins over a filled one in a merge."""
import pytest

from mediavocab import Credit, EntityKind, EntityRef, MediaType, RelationRole, Release, Work
from mediavocab.text import merge, merge_releases

FILLED_OVER_EMPTY = [
    ({"mb": ""}, {"mb": "1"}, {"mb": "1"}),
    ({"mb": " "}, {"mb": "1"}, {"mb": "1"}),
    ({"mb": "", "dz": "5"}, {"mb": "1", "dz": "5"}, {"mb": "1", "dz": "5"}),
    ({"imdb": ""}, {"imdb": "nm0898288"}, {"imdb": "nm0898288"}),
    ({"mb": "", "dz": "5"}, {"dz": "5"}, {"mb": "", "dz": "5"}),
]
BOTH_ORDERS = pytest.mark.parametrize("swap", [False, True], ids=["first", "second"])


def work(media_type, ids=None, person_ids=None):
    credits = [] if person_ids is None else [Credit(
        entity=EntityRef(name="Prince", kind=EntityKind.PERSON, external_ids=person_ids),
        relation_role=RelationRole.PERFORMER)]
    return Work(title="Intro", media_type=media_type, external_ids=ids or {}, credits=credits)


@BOTH_ORDERS
@pytest.mark.parametrize("media_type", [MediaType.MUSIC, MediaType.MOVIE])
@pytest.mark.parametrize("first, second, expected", FILLED_OVER_EMPTY)
def test_the_ids_of_a_person(first, second, expected, media_type, swap):
    records = [work(media_type, person_ids=first), work(media_type, person_ids=second)]
    merged = merge(*records[::-1] if swap else records)
    assert [c.entity.external_ids for c in merged.credits] == [expected]


@BOTH_ORDERS
@pytest.mark.parametrize("media_type", [MediaType.MUSIC, MediaType.MOVIE])
@pytest.mark.parametrize("first, second, expected", FILLED_OVER_EMPTY)
def test_the_ids_of_a_work_and_a_release(first, second, expected, media_type, swap):
    ids = [second, first] if swap else [first, second]
    assert merge(*[work(media_type, ids=i) for i in ids]).external_ids == expected
    releases = [Release(work=work(media_type), external_ids=i) for i in ids]
    assert merge_releases(*releases).external_ids == expected


def test_the_first_of_two_filled_ids_stays():
    records = [work(MediaType.MOVIE, ids={"imdb": "tt1"}), work(MediaType.MOVIE, ids={"imdb": "tt2"})]
    assert merge(*records).external_ids == {"imdb": "tt1"}
