import logging

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)
try:
    from led_interface.gui._main import (  # noqa: F401
        start_as_webserver,
        start_gui_as_standalone,
    )
except ImportError as e:
    raise e

try:
    import led_interface.gui._resize_handler as GlobalResizeHandler  # noqa: F401
except ImportError as e:
    raise e
