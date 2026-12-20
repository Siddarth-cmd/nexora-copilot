"""Jooble India search. Results are displayed transiently and linked to Jooble."""

import json
import re
import threading
import time
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.ai.job_intelligence.providers import JobProviderError

_HOST = "in.jooble.org"
_DAILY_BUDGET = 80  # Keep a margin below the documented free-plan limit.


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_listings(key, query, limit):
    request = Request(
        f"https://{_HOST}/api/{key}",
        data=json.dumps(
            {"keywords": query, "location": "India", "page": 1, "ResultOnPage": limit}
        ).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            body = response.read(1_000_001)
        if len(body) > 1_000_000:
            raise JobProviderError("Jooble response exceeded the size limit.")
        return json.loads(body)
    except HTTPError as exc:
        if exc.code == 429:
            raise JobProviderError("Jooble quota exhausted.") from None
        if exc.code in (401, 403):
            raise JobProviderError("Jooble rejected the India API credential.") from None
        raise JobProviderError("Jooble India is temporarily unavailable.") from None
    except (URLError, OSError, ValueError):
        raise JobProviderError("Jooble India is temporarily unavailable.") from None


class JoobleIndiaProvider:
    name = "Jooble India"
    is_mock = False

    def __init__(self, fetcher=request_listings):
        self.fetcher = fetcher
        self.lock = threading.Lock()
        self.day = None
        self.count = 0
        self.last = 0.0

    def search(self, query, *, limit, key=None):
        if not key or not re.fullmatch(r"[A-Za-z0-9_-]{8,160}", key):
            raise JobProviderError("Configure an authorized Jooble India API key.")
        limit = min(max(int(limit), 1), 25)
        date = datetime.now(UTC).date()
        with self.lock:
            if self.day != date:
                self.day, self.count = date, 0
            if self.count >= _DAILY_BUDGET or time.monotonic() - self.last < 2:
                raise JobProviderError("Jooble search limit reached. Please wait.")
            self.count += 1
            self.last = time.monotonic()
            try:
                payload = self.fetcher(key, query.strip()[:100] or "internship", limit)
            except JobProviderError as exc:
                if str(exc) == "Jooble quota exhausted.":
                    self.count = _DAILY_BUDGET
                raise
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise JobProviderError("Jooble returned an invalid response.")
        results = []
        seen = set()
        for item in payload["jobs"][:limit]:
            if not isinstance(item, dict):
                continue
            try:
                url = urlsplit(str(item.get("link") or ""))
                if (
                    url.scheme != "https"
                    or url.hostname not in {_HOST, "jooble.org", "www.jooble.org"}
                    or url.username
                    or url.password
                ):
                    continue
            except ValueError:
                continue
            title, company, location = (
                str(item.get(field) or "").strip()[:200]
                for field in ("title", "company", "location")
            )
            link = url.geturl()
            if not title or not company or not location or link in seen:
                continue
            seen.add(link)
            results.append(
                {
                    "title": title,
                    "company": company,
                    "location": location,
                    "employment": str(item.get("type") or "")[:120],
                    "url": link,
                    "source": self.name,
                    "retrieved": datetime.now(UTC).isoformat(),
                }
            )
        return results
