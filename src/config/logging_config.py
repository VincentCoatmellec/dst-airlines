import logging


def setup_logging(level: int = logging.INFO) -> None:
    """ Configures the root logger. Must be called once, by an entry point
    (a script under jobs/ or scripts/), before any log line is emitted —
    library modules under src/ must never call this themselves, only
    logging.getLogger(__name__). """
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )
