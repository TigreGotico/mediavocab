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


def test_availability_windows_overlap_across_time_zones_is_rejected():
    # 12:30+02:00 is 10:30 UTC, inside the 10:00-11:00 UTC window.
    with pytest.raises(ValueError, match="overlap"):
        Release(work=Work(title="A", media_type=MediaType.MOVIE), availability_windows=[
            AvailabilityWindow(start="2025-01-01T10:00:00+00:00", end="2025-01-01T11:00:00+00:00"),
            AvailabilityWindow(start="2025-01-01T12:30:00+02:00", end="2025-01-01T13:00:00+02:00"),
        ])


def test_availability_windows_adjacent_across_time_zones_are_accepted():
    # 12:00+02:00-13:00+02:00 is 10:00-11:00 UTC; the second starts at 11:00 UTC.
    r = Release(work=Work(title="A", media_type=MediaType.MOVIE), availability_windows=[
        AvailabilityWindow(start="2025-01-01T11:00:00+00:00", end="2025-01-01T12:00:00+00:00"),
        AvailabilityWindow(start="2025-01-01T12:00:00+02:00", end="2025-01-01T13:00:00+02:00"),
    ])
    assert len(r.availability_windows) == 2
