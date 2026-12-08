"""Last.fm refusing a free API key (HTTP 403, error 33 "Pro Required") must not take other things down with it."""

import httpx
import numpy as np
import pytest

from crate import contract, health, tags, weekly
from crate.http import Http, HttpError
from crate.lastfm import LastFm, ProRequired

PRO_BODY = {"message": "Pro Required - The owner of this API key must have an active Pro subscription", "error": 33}


def lastfm(status=403, body=PRO_BODY, calls=None):
    def handler(request):
        if calls is not None:
            calls.append(request.url.params["method"])
        return httpx.Response(status, json=body)

    return LastFm(Http(transport=httpx.MockTransport(handler), sleep=lambda s: None), "key")


def test_pro_required_has_its_own_error():
    with pytest.raises(ProRequired, match="Pro"):
        lastfm().similar_artists("Burial", 1)


def test_other_403_stays_an_http_error():
    with pytest.raises(HttpError):
        lastfm(body={"message": "Suspended API key", "error": 26}).similar_artists("Burial", 1)


class FakeDeezer:
    def search_artist(self, artist):
        return 1

    def related_artists(self, artist_id):
        return [{"id": 2}]

    def top_titles(self, artist_id, limit):
        return [("Deezer Artist", "Deezer Song")]


class FakeListenBrainz:
    def radio(self, artist):
        return [("LB Artist", "LB Song")]


def test_taste_still_uses_other_sources_when_lastfm_refuses():
    library = {"tracks": {"a": {"family": "jazz", "artists": ["X"], "title": "Y"}}}
    out = weekly.gather_taste(library, "jazz", lastfm(), FakeListenBrainz(), FakeDeezer(), np.random.default_rng(0))
    assert out == [("LB Artist", "LB Song"), ("Deezer Artist", "Deezer Song")]


def test_tag_fetch_stops_at_first_refusal_and_keeps_old_tags():
    calls = []
    store = {"A": {"lastfm": ["old"], "fetched_at": "2026-01-01"}}
    fetched = tags.fetch_lastfm(lastfm(calls=calls), store, ["A", "B", "C"], "2026-12-08")
    assert fetched == 0
    assert calls == ["artist.gettoptags"]
    assert store == {"A": {"lastfm": ["old"], "fetched_at": "2026-01-01"}}


def test_tag_fetch_counts_only_successes():
    store = {}
    ok = {"toptags": {"tag": [{"name": "dubstep", "count": 100}]}}
    assert tags.fetch_lastfm(lastfm(200, ok), store, ["A", "B"], "2026-12-08") == 2
    assert store["B"]["fetched_at"] == "2026-12-08"


def test_health_reports_pro_required_as_warning():
    c = health.reachable("Last.fm", lambda: lastfm().similar_artists("Burial", 1), "lastfm")
    assert c.ok and c.warn and c.runbook == "lastfm"
    assert "Pro" in c.message and "HTTP" not in c.message


def test_contract_does_not_report_pro_required_as_api_change():
    probes = {"lastfm track.getsimilar": lambda: lastfm().call("track.getsimilar", artist="a", track="b")}
    assert contract.run(probes) == []
