"""ListenBrainz tag radio: the free source of discovery candidates (works without a token)."""

import httpx
import numpy as np

from crate import contract, weekly
from crate.http import Http
from crate.lastfm import LastFm
from crate.listenbrainz import ListenBrainz


def meta(artist, title):
    return {"artist": {"name": f"{artist} feat. Guest", "artists": [{"name": artist}]}, "recording": {"name": title}}


META = {"1": meta("A", "one"), "2": meta("A", "two"), "3": meta("A", "three"), "4": meta("B", "four")}


def listenbrainz(token=None, seen=None, cache_dir=None, mbids=("1", "2", "3", "4", "unknown")):
    def handler(request):
        if seen is not None:
            seen.append(request)
        if request.url.path == "/1/lb-radio/tags":
            return httpx.Response(200, json=[{"recording_mbid": m} for m in mbids])
        return httpx.Response(200, json=META)

    return ListenBrainz(Http(cache_dir=cache_dir, transport=httpx.MockTransport(handler), sleep=lambda s: None), token)


def test_tag_tracks_names_the_recordings_and_caps_each_artist():
    # first credited artist (Deezer matches on it), at most 2 per artist, recordings without metadata dropped
    assert listenbrainz().tag_tracks("dub techno") == [("A", "one"), ("A", "two"), ("B", "four")]


def test_tag_tracks_needs_no_token_but_sends_one_if_set():
    seen = []
    listenbrainz(seen=seen).tag_tracks("house")
    assert all("Authorization" not in r.headers for r in seen)
    seen.clear()
    listenbrainz("tok", seen=seen).tag_tracks("house")
    assert [r.headers["Authorization"] for r in seen] == ["Token tok", "Token tok"]


def test_tag_tracks_is_not_cached_so_each_day_differs(tmp_path):
    seen = []
    lb = listenbrainz(seen=seen, cache_dir=tmp_path)
    lb.tag_tracks("house")
    lb.tag_tracks("house")
    assert len(seen) == 4


def test_unknown_tag_makes_one_call():
    seen = []
    assert listenbrainz(seen=seen, mbids=()).tag_tracks("nothing") == []
    assert len(seen) == 1


def test_discovery_works_without_lastfm():
    out = weekly.gather_discovery("classical", None, listenbrainz(), np.random.default_rng(0))
    assert out == [("A", "one"), ("A", "two"), ("B", "four")]


def test_discovery_survives_lastfm_refusing():
    refuse = httpx.MockTransport(lambda r: httpx.Response(403, json={"message": "Pro Required", "error": 33}))
    out = weekly.gather_discovery("classical", LastFm(Http(transport=refuse), "k"), listenbrainz(), np.random.default_rng(0))
    assert ("B", "four") in out


def test_contract_covers_listenbrainz():
    lb = listenbrainz()
    assert contract.run(contract.listenbrainz_probes(lb)) == []
    assert len(contract.listenbrainz_probes(lb)) == 2
