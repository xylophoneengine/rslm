"""
This module is used to handle internally to indicate that SIGINT was received.
Do take care, that signals are handled asynchronously in the main thread.
In other words, if the main thread is not alive, blocked, or, waiting on an event,
then SIGINT will only processed once the main thread is freed.
"""
import logging
import signal
import threading

logging.getLogger(__name__).addHandler(logging.NullHandler())
logging.basicConfig(level=logging.DEBUG)
LOGGER = logging.getLogger(__name__)


SIGINT_RECEIVED: threading.Event = threading.Event()


def _keyboard_interrupt_handler(signum, frame) -> None:
    LOGGER.critical("SIGINT received. Notifying threads.")
    SIGINT_RECEIVED.set()
    raise KeyboardInterrupt()


signal.signal(signal.SIGINT, _keyboard_interrupt_handler)
