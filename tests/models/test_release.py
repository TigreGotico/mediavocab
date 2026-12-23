import pytest

from mediavocab import (
    AvailabilityWindow, MediaType, Release, ReleasePackaging, StreamMode, Work,
)


def test_release_defaults(blade_runner):
    r = Release(work=blade_runner)
    assert r.stream_mode == StreamMode.ON_DEMAND
    assert r.packaging is None
    assert r.uri == ""
    assert r.match_confidence == 0.0


def test_packaging_independent_of_work(blade_runner):
    r = Release(work=blade_runner, packaging=ReleasePackaging.DELUXE)
    assert r.packaging is ReleasePackaging.DELUXE
    # Work-level edition is unaffected
    assert blade_runner.variant_kind is None


def test_radio_release_continuous():
    station = Work(title="BBC Radio 4", media_type=MediaType.RADIO,
                   broadcaster_country="GB")
    r = Release(work=station, uri="https://example/stream",
                stream_mode=StreamMode.CONTINUOUS)
    assert r.stream_mode == StreamMode.CONTINUOUS


def _windows(*pairs):
    return Release(
        work=Work(title="A", media_type=MediaType.MOVIE),
        availability_windows=[AvailabilityWindow(start=s, end=e) for s, e in pairs],
    ).availability_windows


@pytest.mark.parametrize("pairs", [
    # 12:30+02:00 is 10:30 UTC, inside the 10:00-11:00 UTC window.
    [("2025-01-01T10:00:00+00:00", "2025-01-01T11:00:00+00:00"),
     ("2025-01-01T12:30:00+02:00", "2025-01-01T13:00:00+02:00")],
    # A time with a zone beside one without.
    [("2025-01-01T10:00:00-05:00", "2025-01-01T11:00:00-05:00"),
     ("2025-01-01T12:00:00", "2025-01-01T17:00:00")],
    # "00.5" sorts before "00Z" as text, and is later.
    [("2025-01-01T10:00:00Z", "2025-01-01T11:00:00.5Z"),
     ("2025-01-01T11:00:00Z", "2025-01-01T12:00:00Z")],
    # The open-ended window is last as text and first in time.
    [("2025-01-01T10:00:00Z", "2025-01-01T11:00:00Z"),
     ("2025-01-01T11:30:00+02:00", None)],
])
def test_windows_that_overlap_only_in_real_time_load_with_a_warning(pairs):
    with pytest.warns(UserWarning, match="availability_window"):
        kept = _windows(*pairs)
    assert [(w.start, w.end) for w in kept] == pairs


@pytest.mark.parametrize("pairs, message", [
    ([("2025-01-01", "2025-03-01"), ("2025-02-01", "2025-04-01")], "overlap"),
    ([("2025-01-01T10:00:00Z", "2025-01-01T12:00:00Z"),
      ("2025-01-01T11:00:00Z", "2025-01-01T13:00:00Z")], "overlap"),
    ([("2025-01-01", None), ("2025-02-01", "2025-03-01")], "must be the last"),
])
def test_windows_that_overlap_as_written_are_rejected(pairs, message):
    with pytest.raises(ValueError, match=message):
        _windows(*pairs)


@pytest.mark.parametrize("pairs", [
    # Midnight of a day, written with and without the time.
    [("2024-12-31", "2025-01-01T00:00:00"), ("2025-01-01", "2025-01-02")],
    # 01:00+02:00 is 23:00 UTC of the day before.
    [("2024-12-31", "2025-01-01T01:00:00+02:00"), ("2025-01-01", "2025-01-02")],
    # The first of a month, and of a year, written in full and in short.
    [("2024-12", "2025-02-01"), ("2025-02", "2025-03")],
    [("2024", "2025-01-01"), ("2025", "2026")],
    # The same moment with and without a fraction.
    [("2025-01-01T10:00:00Z", "2025-01-01T11:00:00Z"),
     ("2025-01-01T11:00:00.0Z", "2025-01-01T12:00:00Z")],
])
def test_windows_that_touch_only_as_written_load_without_a_warning(pairs, recwarn):
    assert [(w.start, w.end) for w in _windows(*pairs)] == pairs
    assert not recwarn.list


def test_separate_windows_give_no_warning(recwarn):
    _windows(("2025-01-01", "2025-02-01"), ("2025-02-01", None))
    assert not recwarn.list


def test_availability_windows_adjacent_across_time_zones_are_accepted():
    # 12:00+02:00-13:00+02:00 is 10:00-11:00 UTC; the second starts at 11:00 UTC.
    r = Release(work=Work(title="A", media_type=MediaType.MOVIE), availability_windows=[
        AvailabilityWindow(start="2025-01-01T11:00:00+00:00", end="2025-01-01T12:00:00+00:00"),
        AvailabilityWindow(start="2025-01-01T12:00:00+02:00", end="2025-01-01T13:00:00+02:00"),
    ])
    assert len(r.availability_windows) == 2
