"""ListenBrainz: free candidates for Crate Daily (build spec §14.6).

Tag radio feeds the discovery picks and needs no token. Artist radio feeds the taste picks and is used only when
``LISTENBRAINZ_TOKEN`` is set. A failure never stops the mix: it is built from the other sources.
"""

from __future__ import annotations

import logging
from collections import Counter

from .http import Http

API = "https://api.listenbrainz.org/1/explore/lb-radio"
TAG_API = "https://api.listenbrainz.org/1/lb-radio/tags"
METADATA_API = "https://api.listenbrainz.org/1/metadata/recording/"
PER_ARTIST = 2  # some niche tags are dominated by one artist
log = logging.getLogger(__name__)


class ListenBrainz:
    def __init__(self, http: Http, token: str | None):
        self.http = http
        self.token = token

    def _headers(self) -> dict:
        return {"Authorization": f"Token {self.token}"} if self.token else {}

    def tag_recordings(self, tag: str, count: int = 50) -> list[dict]:
        """``[{"recording_mbid", ...}]``: a random sample of recordings tagged ``tag``. Not cached, so it varies."""
        params = {"tag": tag, "pop_begin": 0, "pop_end": 100, "count": count}
        return self.http.get(TAG_API, params=params, headers=self._headers()) or []

    def recording_metadata(self, mbids: list[str]) -> dict:
        """``{mbid: {"artist", "recording"}}`` for the recordings ListenBrainz knows."""
        params = {"recording_mbids": ",".join(mbids), "inc": "artist"}
        return self.http.get(METADATA_API, params=params, headers=self._headers()) or {}

    def tag_tracks(self, tag: str, count: int = 50) -> list[tuple[str, str]]:
        """``[(first credited artist, title)]`` for a community tag, at most ``PER_ARTIST`` each."""
        mbids = [r["recording_mbid"] for r in self.tag_recordings(tag, count)]
        if not mbids:
            return []
        meta = self.recording_metadata(mbids)
        per_artist: Counter = Counter()
        out = []
        for mbid in mbids:
            m = meta.get(mbid) or {}
            credited = (m.get("artist") or {}).get("artists") or [{}]
            artist, title = credited[0].get("name"), (m.get("recording") or {}).get("name")
            if artist and title and per_artist[artist.casefold()] < PER_ARTIST:
                per_artist[artist.casefold()] += 1
                out.append((artist, title))
        return out

    def radio(self, artist: str) -> list[tuple[str, str]]:
        """``[(artist, title)]`` from an artist-seeded LB Radio playlist (JSPF)."""
        if not self.token:
            return []
        try:
            body = self.http.get(
                API,
                params={"prompt": f"artist:({artist})", "mode": "easy"},
                headers=self._headers(),
                cache=True,
            )
        except Exception as e:
            log.info("ListenBrainz unavailable: %s", e)
            return []
        tracks = (((body or {}).get("payload") or {}).get("jspf") or {}).get("playlist", {}).get("track") or []
        return [(t.get("creator", ""), t.get("title", "")) for t in tracks if t.get("creator") and t.get("title")]
