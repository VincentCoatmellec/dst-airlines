""" Module for extracting contextual disruption events (strikes, protests,
closures...) from the GDELT DOC 2.0 API for the airports of our destinations.

GDELT is a free, keyless, global news index. We use it to detect potential
context-based causes of arrival delays (e.g. a strike reported near LHR)
by searching news articles mentioning a destination city alongside a
disruption-related keyword.

NOTE: used specifically as the archive source in
jobs/daily_events.py, for dates older than Event Registry's
free-plan window (~30 days — verified empirically: 30 days back returns
results, 60+ days returns none). GDELT's free DOC 2.0 API applies a rate
limit shared across all users worldwide (we got blocked from two unrelated
networks on the very first request), so fetch_historical() waits 6s between
requests here — daily/recent extraction still goes through Event Registry
(events.py), which has an individual, predictable quota.
"""
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import cast

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.extract.base_extractor import BaseExtractor
from src.config.urls import URLS
from src.config.database import db
from src.models.events import RawEvents

logger = logging.getLogger(__name__)


class GDELTEventsExtractor(BaseExtractor):
    """ Extractor for fetching disruption-related news events from GDELT,
    stored as raw rows in PostgreSQL (raw_events). """

    # Destination airport code -> city name used for the news search
    DESTINATION_CITIES = {
        "LHR": "London",
        "NCE": "Nice",
        "LIS": "Lisbon",
    }

    KEYWORDS = [
        "airport strike",
        "flight disruption",
        "air traffic control strike",
        "airport protest",
        "airport closure",
    ]

    @staticmethod
    def _build_query(city: str, keyword: str) -> str:
        """ Builds a GDELT boolean search query combining a keyword and a city name.

        Args:
            city: Destination city name (e.g. "London")
            keyword: Disruption-related keyword (e.g. "airport strike")

        Returns:
            str: GDELT-compatible query string
        """
        return f'"{keyword}" "{city}"'

    # Rate-limit delay between requests (GDELT documents "1 every 5s" as its
    # shared global limit — 10s leaves a safety margin, since it's shared
    # with every other user of the free API, not just us). This free global
    # quota can be saturated by other users at any given moment regardless
    # of our own pacing — jobs/daily_events.py handles that by not
    # advancing its watermark unless every request succeeded, so the same
    # window is retried on the next run rather than partially lost.
    REQUEST_DELAY_SECONDS = 10
    MAX_RETRIES = 3

    # GDELT has no real pagination for this endpoint (just maxrecords, newest
    # first) — a wide date range can silently drop older matches once a
    # keyword/city pair exceeds that cap. Querying in date sub-windows
    # instead keeps each call's result count away from the cap.
    CHUNK_DAYS = 30

    def _fetch_with_retry(self, params: dict, destination: str, keyword: str) -> dict | None:
        """ Calls self.fetch(), retrying on failure with an increasing
        backoff (one REQUEST_DELAY_SECONDS-sized step per attempt). Returns
        None once MAX_RETRIES is exhausted, so the caller can skip this
        destination/keyword pair instead of aborting the whole backfill.

        Args:
            params: Query params for the GDELT DOC 2.0 API
            destination: Destination airport code, for logging
            keyword: Disruption-related keyword, for logging

        Returns:
            dict | None: The API response, or None if every attempt failed
        """
        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                return self.fetch(URLS["gdelt"]["doc_api"], params)
            except Exception as e:
                logger.error(
                    f"GDELT request failed for {destination}/{keyword} "
                    f"(attempt {attempt}/{self.MAX_RETRIES}): {e}")
                if attempt < self.MAX_RETRIES:
                    time.sleep(self.REQUEST_DELAY_SECONDS * attempt)
        return None

    def fetch_historical(self, start_date: str, end_date: str) -> tuple[int, int]:
        """ Fetch news events for every destination/keyword combination
        over the given date range, and upsert them into raw_events.

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)

        Returns:
            tuple[int, int]: (successes, attempts) — how many
            destination/keyword/date-chunk combinations succeeded, out of
            how many were attempted. Lets the caller require a fully
            successful run before treating this window as done (see
            jobs/daily_events.py).
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        successes = 0
        attempts = 0

        for destination, city in self.DESTINATION_CITIES.items():
            for keyword in self.KEYWORDS:
                chunk_start = start
                while chunk_start <= end:
                    chunk_end = min(chunk_start + timedelta(days=self.CHUNK_DAYS - 1), end)

                    logger.info(
                        f"Searching '{keyword}' near {city} ({destination}) "
                        f"from {chunk_start:%Y-%m-%d} to {chunk_end:%Y-%m-%d}")

                    params = {
                        "query": self._build_query(city, keyword),
                        "mode": "ArtList",
                        "format": "json",
                        "maxrecords": 250,
                        "startdatetime": chunk_start.strftime("%Y%m%d%H%M%S"),
                        "enddatetime": chunk_end.strftime("%Y%m%d%H%M%S"),
                        "sort": "datedesc",
                    }

                    data = self._fetch_with_retry(params, destination, keyword)
                    attempts += 1

                    # Always wait before the next call, whether this one
                    # succeeded or every retry failed — skipping it after a
                    # failure fires the next request almost immediately,
                    # which is what triggers 429s in the first place.
                    time.sleep(self.REQUEST_DELAY_SECONDS)

                    if data is not None:
                        successes += 1
                        articles = data.get("articles", [])
                        logger.info(f"{len(articles)} articles found")
                        self._insert_records(articles, destination, keyword)

                    chunk_start = chunk_end + timedelta(days=1)

        return successes, attempts

    def fetch_daily(self) -> None:
        """ Fetch events mentioned in news articles over the last 24h. """
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=1)
        self.fetch_historical(
            start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"))

    @staticmethod
    def _extract_event_date(article: dict) -> date | None:
        """ Extracts and parses the article's publication date, as returned
        by GDELT (field "seendate", format YYYYMMDDTHHMMSSZ).

        Args:
            article: Raw article dict from the GDELT API

        Returns:
            date | None: Parsed publish date, or None if missing/unparseable
        """
        raw_date = article.get("seendate")
        if not raw_date:
            return None
        try:
            return datetime.strptime(raw_date, "%Y%m%dT%H%M%SZ").date()
        except ValueError:
            logger.warning(f"Unparseable event date: {raw_date!r}")
            return None

    def _insert_records(self, articles: list, destination: str, keyword: str) -> int:
        """ Upsert parsed article/event records into PostgreSQL (raw_events).
        Deduplicates on the article URL so the same article found via
        several keywords keeps a single row (matched keywords are then
        merged, not overwritten).

        Args:
            articles: List of raw article dicts from the GDELT API
            destination: Destination airport code these articles relate to
            keyword: Keyword that matched to produce these articles

        Returns:
            int: Number of rows upserted
        """
        inserted = 0

        with db.get_session() as session:
            for article in articles:
                # GDELT gives no article-specific id, only a URL, used here
                # as the dedup key — unlike events.py (Event Registry) which
                # uses its own "uri" instead. See the comment there for why
                # raw_events.id intentionally doesn't mean the same thing
                # across sources, and why it's not worth unifying.
                url = article.get("url")
                if not url:
                    continue

                existing = session.get(RawEvents, url)
                existing_keywords = cast(list, existing.matched_keywords) if existing else None
                matched_keywords = sorted(set(existing_keywords or []) | {keyword})

                stmt = pg_insert(RawEvents).values(
                    id=url,
                    source="gdelt",
                    destination=destination,
                    event_date=self._extract_event_date(article),
                    matched_keywords=matched_keywords,
                    raw=article,
                    fetched_at=datetime.now(timezone.utc),
                ).on_conflict_do_update(
                    index_elements=["id"],
                    set_={
                        "source": "gdelt",
                        "destination": destination,
                        "event_date": self._extract_event_date(article),
                        "matched_keywords": matched_keywords,
                        "raw": article,
                        "fetched_at": datetime.now(timezone.utc),
                    }
                )

                try:
                    session.execute(stmt)
                    inserted += 1
                except Exception as e:
                    logger.error(f"Error upserting event {url}: {e}")

        logger.info(f"{inserted} events upserted into raw_events")
        return inserted

    def extract(self) -> None:
        """ Main method to trigger the extraction process. Fetches events
        from the last 24h. """
        self.fetch_daily()
