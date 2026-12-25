"""Release numbers that are out of range raise."""


# ---------------------------------------------------------------------------
# Release numeric-field validators (sample_rate / frame_rate / match_confidence)
# ---------------------------------------------------------------------------

def test_release_rejects_negative_sample_rate():
    import pytest
    from mediavocab import Release, Work, MediaType
    with pytest.raises(ValueError, match="sample_rate"):
        Release(work=Work(title="x", media_type=MediaType.MUSIC),
                sample_rate=-1)


def test_release_rejects_zero_frame_rate():
    import pytest
    from mediavocab import Release, Work, MediaType
    with pytest.raises(ValueError, match="frame_rate"):
        Release(work=Work(title="x", media_type=MediaType.MOVIE),
                frame_rate=0.0)


def test_release_rejects_match_confidence_out_of_range():
    import pytest
    from mediavocab import Release, Work, MediaType
    with pytest.raises(ValueError, match="match_confidence"):
        Release(work=Work(title="x", media_type=MediaType.MOVIE),
                match_confidence=1.5)
    with pytest.raises(ValueError, match="match_confidence"):
        Release(work=Work(title="x", media_type=MediaType.MOVIE),
                match_confidence=-0.1)


def test_release_accepts_sensible_numeric_fields():
    from mediavocab import Release, Work, MediaType
    r = Release(work=Work(title="x", media_type=MediaType.MOVIE),
                sample_rate=48000, frame_rate=23.976,
                match_confidence=0.92)
    assert r.sample_rate == 48000
    assert r.frame_rate == 23.976
    assert r.match_confidence == 0.92
