"""Cached, counted HTTP for build.py. A cached answer costs no request."""
import hashlib
import json
import time
from pathlib import Path

import requests

AGENT = {"User-Agent": "match-set-builder/1.0 (research data set)"}
PAUSE = {"query.wikidata.org": 2.0, "musicbrainz.org": 1.5,
         "openlibrary.org": 1.5, "api.tvmaze.com": 0.7, "dbpedia.org": 2.0}


class Fetcher:
    def __init__(self, cache: Path):
        cache.mkdir(parents=True, exist_ok=True)
        self.cache = cache
        self.sent = 0

    def get(self, url: str, params: dict):
        key = hashlib.sha1(json.dumps([url, params], sort_keys=True).encode()).hexdigest()
        path = self.cache / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        host = url.split("/")[2]
        for attempt in range(4):
            time.sleep(PAUSE[host] + 15 * attempt)
            self.sent += 1
            with (self.cache / "sent.log").open("a") as log:
                log.write(host + "\n")
            if host == "query.wikidata.org":
                response = requests.post(url, data=params, headers=AGENT, timeout=90)
            else:
                response = requests.get(url, params=params, headers=AGENT, timeout=60)
            if response.status_code == 429:
                raise SystemExit(f"{host} answers 429: stop, and run again later")
            if response.status_code not in (500, 502, 503, 504):
                break
        response.raise_for_status()
        path.write_text(response.text, encoding="utf-8")
        return response.json()

    def sparql(self, query: str) -> list:
        rows = self.get("https://query.wikidata.org/sparql",
                        {"query": query, "format": "json"})["results"]["bindings"]
        return [{k: v["value"] for k, v in row.items()} for row in rows]
