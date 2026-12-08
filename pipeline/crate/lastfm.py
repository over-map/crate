"""Last.fm (free API key): similar tracks and artists for Weekly Mix candidates."""

from __future__ import annotations

from .http import Http, HttpError

API = "https://ws.audioscrobbler.com/2.0/"


class ProRequired(RuntimeError):
    """The key's owner has no Last.fm Pro subscription, so Last.fm refuses the call (HTTP 403, error 33)."""


class LastFm:
    def __init__(self, http: Http, api_key: str):
        self.http = http
        self.api_key = api_key

    def call(self, method: str, **params) -> dict:
        try:
            body = self.http.get(API, params={"method": method, "api_key": self.api_key, "format": "json", **params}, cache=True)
        except HttpError as e:
            if e.status == 403 and "Pro Required" in e.body:
                raise ProRequired("Last.fm now requires a Pro subscription for this API key") from e
            raise
        if not body or "error" in body:
            return {}
        return body

    def similar_tracks(self, artist: str, title: str, limit: int = 50) -> list[tuple[str, str]]:
        """``[(artist, title)]`` similar to a track."""
        res = self.call("track.getsimilar", artist=artist, track=title, limit=limit, autocorrect=1)
        return [(t["artist"]["name"], t["name"]) for t in (res.get("similartracks") or {}).get("track") or []]

    def similar_artists(self, artist: str, limit: int = 20) -> list[str]:
        res = self.call("artist.getsimilar", artist=artist, limit=limit, autocorrect=1)
        return [a["name"] for a in (res.get("similarartists") or {}).get("artist") or []]

    def artist_tags(self, artist: str) -> list[dict]:
        """Raw ``[{"name", "count"}]`` top tags of an artist (count 0–100)."""
        res = self.call("artist.gettoptags", artist=artist, autocorrect=1)
        return [{"name": t["name"], "count": int(t.get("count", 0))} for t in (res.get("toptags") or {}).get("tag") or []]

    def tag_top_tracks(self, tag: str, limit: int = 50, page: int = 1) -> list[tuple[str, str]]:
        """``[(artist, title)]`` most played under a community tag (used for discovery)."""
        res = self.call("tag.gettoptracks", tag=tag, limit=limit, page=page)
        return [(t["artist"]["name"], t["name"]) for t in (res.get("tracks") or {}).get("track") or []]

    def top_tracks(self, artist: str, limit: int = 5) -> list[tuple[str, str]]:
        res = self.call("artist.gettoptracks", artist=artist, limit=limit, autocorrect=1)
        return [(artist, t["name"]) for t in (res.get("toptracks") or {}).get("track") or []]
