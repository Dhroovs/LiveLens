"""Source adapters return normalized fields alongside minimized source snapshots."""

import calendar
import logging
import math
import os
import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from threading import Event
from time import monotonic
from typing import Protocol

import feedparser
import praw
import requests
from prawcore import RequestException, ResponseException

from livelens.schema import digest


class Connector(Protocol):
    def poll(self, checkpoint: str | None) -> tuple[list[dict], str | None]: ...


class Unavailable(RuntimeError):
    pass


class HTTP:
    def __init__(self, timeout, attempts, stop, on_retry: Callable):
        self.timeout = timeout
        self.attempts = attempts
        self.stop = stop
        self.on_retry = on_retry
        self.retry_deadline = 0.0

    def retry(self, call):
        for attempt in range(self.attempts):
            if self.stop.is_set():
                raise Unavailable("Polling interrupted")
            try:
                return call()
            except (requests.RequestException, RequestException, ResponseException) as exc:
                response = getattr(exc, "response", None)
                status = getattr(response, "status_code", None)
                if status and status not in {408, 429} and status < 500:
                    raise
                delay = 0.4 * 2**attempt + random.uniform(0, 0.25)
                header = response.headers.get("Retry-After") if response is not None else None
                if header:
                    try:
                        server_delay = float(header)
                    except ValueError:
                        try:
                            seconds = parsedate_to_datetime(header) - datetime.now(UTC)
                            server_delay = seconds.total_seconds()
                        except (ValueError, TypeError, OverflowError):
                            server_delay = 0
                    if math.isfinite(server_delay) and server_delay > 0:
                        self.retry_deadline = max(self.retry_deadline, monotonic() + server_delay)
                        delay = max(delay, server_delay)
                if delay > 30:
                    raise Unavailable(
                        "Server requested a retry delay beyond the polling budget"
                    ) from exc
                if attempt + 1 == self.attempts:
                    raise
                self.on_retry(status)
                if self.stop.wait(delay):
                    raise Unavailable("Polling interrupted") from exc

    def get(self, url):
        def request():
            response = requests.get(
                url, timeout=self.timeout, headers={"User-Agent": "LiveLens/0.1"}
            )
            response.raise_for_status()
            return response

        return self.retry(request)


class HackerNews:
    base = "https://hacker-news.firebaseio.com/v0"

    def __init__(self, http, config):
        self.http = http
        self.config = config

    def poll(self, checkpoint):
        ids = self.http.get(f"{self.base}/newstories.json").json()[: self.config.limit]
        previous = set(map(int, checkpoint.split(","))) if checkpoint else set()
        records = []
        completed = []
        for item_id in ids:
            if item_id not in previous:
                item = self.http.get(f"{self.base}/item/{item_id}.json").json()
                if item is None:
                    continue
                if item.get("type") == "story" and not (item.get("dead") or item.get("deleted")):
                    records.append(
                        {
                            "source_record_id": str(item_id),
                            "event_type": "story",
                            "title": item.get("title"),
                            "content": item.get("text"),
                            "public_snapshot": {
                                key: item.get(key)
                                for key in ("id", "title", "text", "time", "url", "type")
                            },
                            "canonical_url": item.get("url")
                            or f"https://news.ycombinator.com/item?id={item_id}",
                            "published_at": from_epoch(item.get("time")),
                            "source_metadata": {
                                "score": item.get("score"),
                                "comments": item.get("descendants"),
                            },
                        }
                    )
            completed.append(str(item_id))
        return records, ",".join(completed)


def from_epoch(value):
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(value, UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return "invalid-source-timestamp"


class RSS:
    def __init__(self, http, config):
        self.http = http
        self.config = config

    def poll(self, checkpoint):
        records = []
        failed = 0
        for name, url in self.config.feeds.items():
            try:
                feed = feedparser.parse(self.http.get(str(url)).content)
                if not feed.entries and (feed.bozo or not feed.version):
                    raise Unavailable("Invalid RSS or Atom feed")
            except (requests.RequestException, Unavailable):
                failed += 1
                logging.getLogger("livelens").warning(
                    "Feed unavailable", extra={"source": "rss", "operation": "poll_feed"}
                )
                continue
            for item in feed.entries[: self.config.limit]:
                link = item.get("link")
                identity = item.get("id") or link
                parsed = item.get("published_parsed") or item.get("updated_parsed")
                timestamp = item.get("published") or item.get("updated")
                summary = item.get("summary")
                if summary:
                    summary = summary[:2000]
                records.append(
                    {
                        "source_record_id": digest([name, identity]) if identity else None,
                        "event_type": "article",
                        "title": item.get("title"),
                        "content": summary,
                        "canonical_url": link,
                        "published_at": from_epoch(calendar.timegm(parsed))
                        if parsed
                        else timestamp,
                        "source_metadata": {"feed": name},
                        "public_snapshot": {
                            "id": identity,
                            "title": item.get("title"),
                            "description": summary,
                            "link": link,
                            "date": timestamp,
                        },
                    }
                )
        if failed == len(self.config.feeds):
            raise Unavailable("No configured RSS feeds responded successfully")
        return records, checkpoint


def reddit_ready():
    return all(os.getenv(f"REDDIT_{key}") for key in ("CLIENT_ID", "CLIENT_SECRET", "USER_AGENT"))


class Reddit:
    def __init__(self, http, config):
        self.http = http
        self.config = config

    def poll(self, checkpoint):
        if not reddit_ready():
            raise Unavailable("Reddit credentials are missing")
        client = praw.Reddit(
            client_id=os.environ["REDDIT_CLIENT_ID"],
            client_secret=os.environ["REDDIT_CLIENT_SECRET"],
            user_agent=os.environ["REDDIT_USER_AGENT"],
            requestor_kwargs={"timeout": self.http.timeout},
            ratelimit_seconds=0,
        )
        posts = self.http.retry(
            lambda: list(
                client.subreddit("+".join(self.config.subreddits)).new(limit=self.config.limit)
            )
        )
        records = []
        for post in posts:
            content = post.selftext[:20000] or None
            records.append(
                {
                    "source_record_id": post.id,
                    "title": post.title,
                    "event_type": "post",
                    "content": content,
                    "canonical_url": f"https://www.reddit.com{post.permalink}",
                    "published_at": from_epoch(post.created_utc),
                    "source_metadata": {
                        "community": post.subreddit.display_name,
                        "score": post.score,
                        "comments": post.num_comments,
                    },
                    "public_snapshot": {
                        "id": post.id,
                        "title": post.title,
                        "selftext": content,
                        "permalink": post.permalink,
                        "created_utc": post.created_utc,
                    },
                }
            )
        return records, checkpoint


def simulate(count, seed, scenario, topics, rate=0, stop=None):
    """Generate a repeatable source stream, including optional fixture faults."""
    rng = random.Random(seed)
    stop = stop or Event()
    topics = list(topics) or ["Technology"]
    anchor = datetime(2026, 1, 1, tzinfo=UTC)
    tones = [
        ("positive", "delighted", "The improvements are excellent"),
        ("negative", "frustrated", "The results are disappointing"),
        ("neutral", "curious", "The update was published today"),
    ]
    for index in range(count):
        if stop.is_set():
            return
        if index and rate:
            spike = scenario == "burst" and count // 3 <= index < 2 * count // 3
            if stop.wait(1 / (rate * (10 if spike else 1))):
                return
        topic = rng.choice(topics)
        tone, emotion, body = rng.choice(tones)
        if scenario == "burst" and index >= count // 2:
            tone, emotion, body = tones[1]
        delay = 80 if scenario == "recovery" and index % 7 == 0 else 0
        published = anchor + timedelta(seconds=index - delay)
        record = {
            "source_record_id": f"{seed}:{scenario}:{index}",
            "event_type": "synthetic",
            "title": f"{topic} update {index}",
            "content": body,
            "published_at": published.isoformat(),
            "source_metadata": {"fixture_sentiment": tone, "fixture_emotion": emotion},
        }
        if scenario in {"malformed", "recovery"} and index % 10 == 0:
            yield "{broken json"
        elif scenario == "malformed" and index % 10 == 1:
            yield {**record, "title": None}
        elif scenario == "malformed" and index % 10 == 2:
            yield {**record, "published_at": "yesterday"}
        elif scenario == "recovery" and index and index % 10 == 3:
            stop.wait(0.02)
            yield {"simulated_outage": True}
        else:
            yield record
            if scenario in {"malformed", "recovery"} and index % 10 == 4:
                yield record
