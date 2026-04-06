import logging
import signal

from couchvector.services.couchdb_listener import (
    STOP_LISTENER_EVENT,
    listen_changes,
    stop_listener,
)
from couchvector.settings import settings

logging.basicConfig(
    level=getattr(logging, settings.logging.level.upper()),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _handle_signal(_signum, _frame):  # pragma: no cover - exercised via runtime
    logger.info("Worker received shutdown signal")
    stop_listener()


def main() -> None:
    STOP_LISTENER_EVENT.clear()
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    listen_changes()


if __name__ == "__main__":
    main()
