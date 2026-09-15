""" Module for extracting contextual disruption events (strikes, protests,
closures...) from the Event Registry API for the airports of our destinations.

Event Registry is used instead of GDELT (see events_gdelt.py) because it
gives each user an individual, predictable free quota, whereas GDELT's free
DOC 2.0 API appears to apply a rate limit shared across all its users
worldwide — unreliable for a project with a deadline. Requires a free API
key (https://www.newsapi.ai) set as EVENT_REGISTRY_API_KEY in .env.

We store the raw article payload as returned by the API (under "raw") rather
than a hand-picked subset of fields: this is safer against small differences
in the response shape. It's stored in a JSONB column in PostgreSQL (see
src/models/events.py) rather than a fixed set of typed columns, which keeps
the same schema flexibility without needing a separate document store.
"""
import logging
import time
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.extract.base_extractor import BaseExtractor
from src.config.urls import URLS
from src.config.api import APIConfig
from src.config.database import db
from src.models.events import RawEvents

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class EventsExtractor(BaseExtractor):
    """ Extractor for fetching disruption-related news events from Event
    Registry, stored as raw rows in PostgreSQL (raw_events). """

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

    def __init__(self):
        super().__init__()
        self.headers = {"Content-Type": "application/json"}

    def _build_payload(self, city: str, keyword: str, date_start: str,
                        date_end: str, page: int = 1) -> dict:
        """ Builds the Event Registry getArticles request body.

        Args:
            city: Destination city name (e.g. "London")
            keyword: Disruption-related keyword (e.g. "airport strike")
            date_start: Start date (YYYY-MM-DD)
            date_end: End date (YYYY-MM-DD)
            page: Results page number (1-indexed)

        Returns:
            dict: JSON payload for the Event Registry API
        """
        return {
            "action": "getArticles",
            "keyword": [city, keyword],
            "keywordOper": "and",
            "keywordLoc": "title,body",
            "lang": ["eng", "fra"],
            "dateStart": date_start,
            "dateEnd": date_end,
            "articlesPage": page,
            "articlesCount": 100,
            "articlesSortBy": "date",
            "articlesSortByAsc": False,
            "articlesArticleBodyLen": -1,
            "resultType": "articles",
            "dataType": ["news"],
            "apiKey": APIConfig.EVENT_REGISTRY_API_KEY,
        }

    def fetch_historical(self, start_date: str, end_date: str) -> None:
        """ Fetch news events for every destination/keyword combination
        over the given date range, and upsert them into raw_events.

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
        """
        for destination, city in self.DESTINATION_CITIES.items():
            for keyword in self.KEYWORDS:
                logger.info(
                    f"Searching '{keyword}' near {city} ({destination}) "
                    f"from {start_date} to {end_date}")

                payload = self._build_payload(city, keyword, start_date, end_date)

                try:
                    data = self.post(
                        URLS["event_registry"]["get_articles"], payload)
                except Exception as e:
                    logger.error(
                        f"Event Registry request failed for {destination}/{keyword}: {e}")
                    continue

                articles = data.get("articles", {}).get("results", [])
                logger.info(f"{len(articles)} articles found")
                self._insert_records(articles, destination, keyword)

                time.sleep(1)

    def fetch_daily(self) -> None:
        """ Fetch events mentioned in news articles over the last 24h. """
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=1)
        self.fetch_historical(
            start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"))

    @staticmethod
    def _extract_event_date(article: dict) -> date | None:
        """ Extracts and parses the article's publication date, as returned
        by Event Registry (field "date", format YYYY-MM-DD).

        Args:
            article: Raw article dict from the Event Registry API

        Returns:
            date | None: Parsed publish date, or None if missing/unparseable
        """
        raw_date = article.get("date")
        if not raw_date:
            return None
        try:
            return datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            logger.warning(f"Unparseable event date: {raw_date!r}")
            return None

    def _insert_records(self, articles: list, destination: str, keyword: str) -> int:
        """ Upsert raw article/event records into PostgreSQL (raw_events).
        Deduplicates on the article URI so the same article found via
        several keywords keeps a single row (matched keywords are then
        merged, not overwritten).

        Args:
            articles: List of raw article dicts from the Event Registry API
            destination: Destination airport code these articles relate to
            keyword: Keyword that matched to produce these articles

        Returns:
            int: Number of rows upserted
        """
        inserted = 0

        with db.get_session() as session:
            for article in articles:
                # Event Registry's own "uri" is used as the dedup key here
                # rather than "url" (falling back to it only if uri is
                # missing): it's the identifier Event Registry itself
                # builds for deduplication, more stable than a URL (which
                # can vary by tracking params, mobile vs desktop, etc.).
                # This means raw_events.id doesn't mean the same thing
                # across sources (a URL for GDELT rows, an Event Registry
                # id here) — a known, accepted inconsistency: the same
                # article indexed by both sources could end up as two rows
                # instead of one, but stg_events dedupes on (destination,
                # event_date), not on id, so this never affects features_ml.
                uri = article.get("uri") or article.get("url")
                if not uri:
                    continue

                existing = session.get(RawEvents, uri)
                matched_keywords = sorted(
                    set((existing.matched_keywords or []) if existing else []) | {keyword}
                )

                stmt = pg_insert(RawEvents).values(
                    id=uri,
                    source="event_registry",
                    destination=destination,
                    event_date=self._extract_event_date(article),
                    matched_keywords=matched_keywords,
                    raw=article,
                    fetched_at=datetime.now(timezone.utc),
                ).on_conflict_do_update(
                    index_elements=["id"],
                    set_={
                        "source": "event_registry",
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
                    logger.error(f"Error upserting event {uri}: {e}")

        logger.info(f"{inserted} events upserted into raw_events")
        return inserted

    def extract(self) -> None:
        """ Main method to trigger the extraction process. Fetches events
        from the last 24h. """
        self.fetch_daily()
