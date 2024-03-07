import logging
from typing import Callable, Optional


class CustomHandler(logging.Handler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.handle_callable: Optional[Callable] = None

    def emit(self, record: logging.LogRecord):
        if self.handle_callable:
            self.handle_callable(record)

    def reset_handler(self):
        self.handle_callable = None

    def set_handler(self, hcallable: Callable) -> None:
        self.handle_callable = hcallable


def alt_handle(record: logging.LogRecord):
    print("hahahahahahahahah: " + str(record.getMessage()))


logging.root.setLevel(logging.CRITICAL)

# logging.basicConfig(level=logging.CRITICAL)
LOGGER = logging.getLogger(__name__)

handler = CustomHandler(level=logging.DEBUG)
handler.setFormatter(logging.Formatter(""))
COMMS_LOGGER = logging.getLogger(__name__ + "1234")
COMMS_LOGGER.setLevel(logging.DEBUG)
COMMS_LOGGER.addHandler(handler)


LOGGER.debug("ashdfgjsgdfjhdg")
COMMS_LOGGER.debug("test1")
handler.set_handler(alt_handle)
COMMS_LOGGER.debug("test2")
handler.reset_handler()
COMMS_LOGGER.debug("test3")

LOGGER.critical("ashdfgjsgdfjhdg")
