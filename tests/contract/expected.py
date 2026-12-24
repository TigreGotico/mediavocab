"""What each consumer gives for the fixed input of its builder, and the stored enum values."""

# media-archivist and metadatarr write these strings to disk.
STORED_VALUES = {
    "MediaType": "movie short_film episodic_series tv music music_video podcast audiobook "
                 "audio_drama radio book comic game interactive_fiction sound_effect "
                 "procedural_ambient playlist generic not_media control",
    "PlaybackType": "audio video paged interactive unknown",
    "VariantKind": "theatrical directors extended fanedit tv_to_movie movie_to_tv "
                   "preservation colorized remastered upscaled compilation other",
    "ContentForm": "primary trailer teaser excerpt behind_scenes reaction social_clip "
                   "supplement other",
    "ProgrammeFormat": "concert stand_up talk_show reality news sports quiz documentary other",
    "PictureFormat": "black_and_white silent colorized color 2d 3d sd hd 4k widescreen imax other",
    "RelationRole": "creator performer composer lyricist producer featuring remixer conductor "
                    "arranger dj director screenwriter actor cinematographer editor author "
                    "illustrator translator narrator host guest curator developer porter "
                    "publisher label distributor other",
    "EntityKind": "person group organisation series device other",
}

def _credit(name, kind, role, **entity):
    return {"entity": {"name": name, "kind": kind, **entity}, "relation_role": role}


# Only the keys given here are compared.
RECORDS = {
    "radiosoma": [
        {"stream_mode": "continuous", "external_ids": {"soma_fm_channel_id": "groovesalad"},
         "work": {"title": "Groove Salad", "media_type": "radio", "country": "US",
                  "language": "en", "content_genres": ["ambient", "electronic"],
                  "external_ids": {"soma_fm_channel_id": "groovesalad"}, "credits": []}},
        {"title": "Luminis", "media_type": "music",
         "credits": [_credit("Luis Junior", "group", "performer")]},
    ],
    "tunein": {
        "stream_mode": "continuous", "codec": "aac", "bitrate": "128",
        "audio_channels": "stereo", "uri": "https://stream.example.com/r4.aac",
        "work": {"title": "BBC Radio 4", "media_type": "radio", "country": "GB",
                 "programme_format": "talk_show", "content_genres": [], "credits": [],
                 "external_ids": {"tunein_url": "https://tunein.com/radio/?id=s1"}},
    },
    "tutubo": [
        {"title": "Blade Runner", "media_type": "movie", "year": 1982,
         "variant_kind": "directors", "content_genres": ["sci_fi"],
         "release_status": "released", "external_ids": {"youtube": "abc123"},
         "credits": [_credit("Studio", "group", "creator",
                             external_ids={"youtube_channel": "UC1"})]},
        {"stream_mode": "on_demand", "platform": "youtube",
         "uri": "https://youtu.be/abc123", "external_ids": {"youtube": "abc123"},
         "accessibility": [{"kind": "captions"}]},
    ],
    "nuvem_de_som": {
        "stream_mode": "on_demand", "codec": "mp3", "bitrate": "128",
        "external_ids": {"soundcloud_track_id": "1234567", "soundcloud_user_id": "42"},
        "work": {"title": "Sunset Set", "media_type": "music", "country": "PT",
                 "content_genres": ["house"],
                 "external_ids": {"soundcloud_track_id": "1234567"},
                 "credits": [_credit("DJ Example", "person", "performer")]},
    },
    "audiobooker": {
        "stream_mode": "on_demand", "release_date": "1895", "audio_language": "en",
        "uri": "https://archive.org/download/x/x.mp3",
        "work": {"title": "The Time Machine", "media_type": "audiobook", "year": 1895,
                 "language": "en", "content_genres": ["sci_fi"],
                 "credits": [_credit("H. G. Wells", "person", "creator")]},
    },
    "pyfanedit": {
        "stream_mode": "on_demand", "uri": "https://fanedit.org/example",
        "external_ids": {"fanedit_id": "1", "fanedit_slug": "example"},
        "work": {"title": "Example Fan Edit", "media_type": "movie",
                 "variant_kind": "fanedit", "content_genres": ["action"], "country": "",
                 "external_ids": {"fanedit_id": "1", "fanedit_slug": "example"},
                 "credits": [_credit("Someone", "person", "editor")]},
    },
    "media_archivist": {"title": "Blade Runner", "medium": "music", "year": 1982},
    "metadatarr": {"title": "Blade Runner", "medium": "movie", "year": 1982},
    "ocp_pipeline": [
        {"title": "Get Lucky", "artist": "Daft Punk", "medium": "music",
         "playback_type": "audio", "role": "query"},
        {"uri": "https://example.com/a.mp3", "stream_mode": "on_demand",
         "work": {"title": "Get Lucky", "media_type": "music"}},
    ],
    "media_classifier": {"title": "music", "medium": "music"},
    # No stream_mode: the provider leaves the default, on_demand, on a live station,
    # though its own docstring says CONTINUOUS. A record must not hold that as right.
    "provider_pyradios": {
        "codec": "MP3", "bitrate": "128",
        "platform": "radio-browser", "external_ids": {"radio_browser_uuid": "x"},
        "work": {"title": "Antena 1", "media_type": "radio", "country": "PT",
                 "content_genres": ["pop", "news"],
                 "external_ids": {"radio_browser_uuid": "x"}},
    },
    "provider_radio_spain": {
        "stream_mode": "continuous",
        "work": {"media_type": "radio", "country": "ES", "language": "es"},
    },
}
