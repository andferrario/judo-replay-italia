"""Client for the JudoManager portal data API.

This is the API the public portal (portal.judomanager.com) calls from the browser. It is not
documented and may change without notice; everything that depends on its shape lives in this package:
here how it is asked, in ``mapper`` what its answers mean.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import requests

from ..source import SourceError

API = "https://datav2.judomanager.com/api/"
_SLUG = re.compile(r"judomanager\.com/competition/([^/?#]+)")


class JudoManagerError(SourceError):
    pass


@dataclass
class Competition:
    id: int
    slug: str
    title: str
    place: str
    date_from: str
    date_to: str
    fragments: list[dict]  # one per day/session, each with its mats and their YouTube video id
    contests: list[dict]
    results: list[dict] = field(default_factory=list)  # official final ranking, one entry per placed athlete


def competition_page(source: str) -> str:
    """The public page of a competition, from its link or slug: where its draws and results are."""
    return f"https://portal.judomanager.com/competition/{slug_from_url(source)}"


def slug_from_url(url: str) -> str:
    """'https://portal.judomanager.com/competition/<slug>/watch' → '<slug>'. A bare slug is returned as is."""
    m = _SLUG.search(url)
    if m:
        return m[1]
    if re.fullmatch(r"[\w-]+", url):
        return url
    raise JudoManagerError(f"Not a JudoManager competition link: {url}")


def fetch(url_or_slug: str, session: requests.Session | None = None) -> Competition:
    s = session or requests.Session()
    slug = slug_from_url(url_or_slug)
    info = _get(s, "Competition/Info", idExternal=slug)
    if not info or "idCompetition" not in info:
        raise JudoManagerError(f"Competition not found: {slug}")
    cid = info["idCompetition"]
    fragments = _get(s, "Competition/GetCompCompetitionsFragments", IdCompetition=cid) or []
    contests = (_get(s, "Contest/Find", IdCompetition=cid, Language="en") or {}).get("contests", [])
    results = _get(s, "Competition/GetResults", IdCompetition=cid, Language="en") or []
    return Competition(
        id=cid,
        slug=slug,
        title=info.get("titleInternational") or info.get("title") or slug,
        place=info.get("place") or "",
        date_from=(info.get("dateFrom") or "")[:10],
        date_to=(info.get("dateTo") or "")[:10],
        fragments=fragments,
        contests=contests,
        results=results,
    )


def _get(s: requests.Session, path: str, **params):
    r = s.get(API + path, params=params, timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()
