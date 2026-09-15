""" Module for extracting contextual disruption events (strikes, protests,
closures...) from the GDELT DOC 2.0 API for the airports of our destinations.

GDELT is a free, keyless, global news index. We use it to detect potential
context-based causes of arrival delays (e.g. a strike reported near LHR)
by searching news articles mentioning a destination city alongside a
disruption-related keyword.

NOTE: used specifically as the archive source in
scripts/load_historical_events.py, for dates older than Event Registry's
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

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.extract.base_extractor import BaseExtractor
from src.config.urls import URLS
from src.config.database import db
from src.models.events import RawEvents

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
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
    # shared global limit — 6s leaves a small safety margin).
    REQUEST_DELAY_SECONDS = 6
    MAX_RETRIES = 3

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

    def fetch_historical(self, start_date: str, end_date: str) -> None:
        """ Fetch news events for every destination/keyword combination
        over the given date range, and upsert them into raw_events.

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")

        for destination, city in self.DESTINATION_CITIES.items():
            for keyword in self.KEYWORDS:
                logger.info(
                    f"Searching '{keyword}' near {city} ({destination}) "
                    f"from {start_date} to {end_date}")

                params = {
                    "query": self._build_query(city, keyword),
                    "mode": "ArtList",
                    "format": "json",
                    "maxrecords": 250,
                    "startdatetime": start.strftime("%Y%m%d%H%M%S"),
                    "enddatetime": end.strftime("%Y%m%d%H%M%S"),
                    "sort": "datedesc",
                }

                data = self._fetch_with_retry(params, destination, keyword)

                # Always wait before the next destination/keyword combo,
                # whether this one succeeded or every retry failed —
                # skipping it after a failure fires the next request almost
                # immediately, which is what triggers 429s in the first
                # place.
                time.sleep(self.REQUEST_DELAY_SECONDS)

                if data is None:
                    continue

                articles = data.get("articles", [])
                logger.info(f"{len(articles)} articles found")
                self._insert_records(articles, destination, keyword)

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
                matched_keywords = sorted(
                    set((existing.matched_keywords or []) if existing else []) | {keyword}
                )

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
