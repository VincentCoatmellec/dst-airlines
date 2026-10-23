from unittest.mock import patch

from src.extract.flights import FlightsExtractor

TOTAL_PAGES = 3


def fake_fetch(failing_pages: set):
    """ Builds a fake `fetch` returning one flight per page (out of
    TOTAL_PAGES), and raising an API 500 error for the given pages.

    Args:
        failing_pages (set): (role, page_number) pairs that must fail,
            e.g. {("destination", 0)}.

    Returns:
        function: A replacement for FlightsExtractor.fetch.
    """
    def fetch(url, params):
        role = "origin" if "origin" in params else "destination"
        page = params["pageNumber"]
        if (role, page) in failing_pages:
            raise Exception("API Error : 500")
        return {
            "operationalFlights": [{"id": f"{role}-{page}"}],
            "page": {"totalPages": TOTAL_PAGES},
        }
    return fetch


def run_extraction(failing_pages: set) -> tuple:
    """ Runs _fetch_and_insert against the fake API, without database
    and without waiting between requests.

    Returns:
        tuple: (ids of the flights sent to the insert step,
                (role, page) pairs requested from the API)
    """
    extractor = FlightsExtractor()
    with patch.object(extractor, "fetch", side_effect=fake_fetch(failing_pages)) as mock_fetch, \
            patch.object(extractor, "_insert_records", side_effect=len) as mock_insert, \
            patch("src.extract.flights.time.sleep"):
        extractor._fetch_and_insert(
            "2026-10-21T00:00:00.000Z", "2026-10-21T23:59:59.000Z")

    inserted = [flight["id"]
                for call in mock_insert.call_args_list
                for flight in call.args[0]]
    requested = [("origin" if "origin" in call.args[1] else "destination",
                  call.args[1]["pageNumber"])
                 for call in mock_fetch.call_args_list]
    return inserted, requested


def test_failed_page_is_skipped_and_the_next_pages_still_load():
    inserted, _ = run_extraction(failing_pages={("destination", 1)})

    assert inserted == [
        "origin-0", "origin-1", "origin-2",
        "destination-0", "destination-2",
    ]


def test_failure_on_first_page_still_loads_the_following_pages():
    # Same situation as prod on 2026-10-21: destination page 0 returned a 500.
    inserted, _ = run_extraction(failing_pages={("destination", 0)})

    assert inserted == [
        "origin-0", "origin-1", "origin-2",
        "destination-1", "destination-2",
    ]


def test_gives_up_after_five_blind_failures_without_crashing():
    every_destination_page = {("destination", page) for page in range(100)}

    inserted, requested = run_extraction(failing_pages=every_destination_page)

    assert inserted == ["origin-0", "origin-1", "origin-2"]
    destination_pages = [page for role, page in requested if role == "destination"]
    assert destination_pages == [0, 1, 2, 3, 4]
