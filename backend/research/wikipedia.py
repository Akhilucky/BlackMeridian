"""Bounded, read-only retrieval from the English Wikipedia API."""
import http.client
import json
import re
import ssl
import time
import unicodedata
from urllib.parse import quote, urlencode

import certifi
from pydantic import BaseModel, Field


class ResearchError(Exception):
    pass


class Source(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    url: str
    excerpt: str = Field(min_length=1, max_length=260)


class ResearchResult(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    sources: list[Source] = Field(max_length=2)


def search(query: str) -> ResearchResult:
    query = " ".join(query.split())
    if not query or len(query) > 200:
        raise ResearchError("Provide a question between 1 and 200 characters.")
    terms = re.sub(r"^(?:what|who|where|when|why|how|which)\s+(?:is|are|was|were|does|did|do)\s+", "", query, flags=re.I).rstrip(" ?") or query
    params = urlencode({"action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": terms, "gsrnamespace": "0", "gsrlimit": "3",
        "prop": "extracts", "exintro": "1", "explaintext": "1", "exchars": "400"})
    context = ssl.create_default_context(cafile=certifi.where())
    connection = http.client.HTTPSConnection("en.wikipedia.org", 443, timeout=8, context=context)
    try:
        connection.request("GET", f"/w/api.php?{params}", headers={
            "User-Agent": "BlackMeridianResearch/0.1 (local research assistant)", "Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ResearchError("Wikipedia is unavailable. Please try again later.")
        body = response.read(131073)
        if len(body) > 131072:
            raise ResearchError("Wikipedia response exceeded the size limit.")
        data = json.loads(body)
        if not isinstance(data, dict) or "error" in data:
            raise ResearchError("Wikipedia returned an invalid response.")
        query_data = data.get("query", {})
        pages = query_data.get("pages", []) if isinstance(query_data, dict) else []
        if not isinstance(pages, list):
            raise ResearchError("Wikipedia returned an invalid response.")
        sources = []
        for page in sorted((p for p in pages if isinstance(p, dict)), key=lambda p: p.get("index") if type(p.get("index")) is int else 999):
            title, excerpt = page.get("title"), page.get("extract")
            if not isinstance(title, str) or not 0 < len(title) <= 300 or not isinstance(excerpt, str):
                continue
            title = "".join(c for c in title if unicodedata.category(c) not in ("Cc", "Cf"))
            excerpt = "".join(c if unicodedata.category(c) != "Cc" else " " for c in excerpt
                              if unicodedata.category(c) != "Cf")
            excerpt = re.sub(r"https?://\S+", "[link omitted]", excerpt, flags=re.I)
            excerpt = " ".join(excerpt.split())
            if not title or not excerpt:
                continue
            excerpt = excerpt[:257].rstrip() + "…" if len(excerpt) > 260 else excerpt
            url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="")
            if len(url) > 600:
                continue
            sources.append(Source(title=title, url=url, excerpt=excerpt))
            if len(sources) == 2:
                break
        return ResearchResult(query=query, sources=sources)
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise ResearchError("Could not reach Wikipedia or read its response.") from exc
    finally:
        connection.close()


class ResearchLimiter:
    """Small in-memory rate limit; resets on process restart."""
    def __init__(self, limit: int = 5, window: float = 60):
        self.limit = limit
        self.window = window
        self.attempts: list[float] = []

    def allow(self) -> bool:
        current = time.monotonic()
        self.attempts = [t for t in self.attempts if current - t < self.window]
        if len(self.attempts) >= self.limit:
            return False
        self.attempts.append(current)
        return True
