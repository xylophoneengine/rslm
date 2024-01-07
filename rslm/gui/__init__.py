import logging

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)
try:
    from rslm.gui._main import start_as_webserver, start_gui_as_standalone  # noqa: F401
except ImportError as e:
    raise e

try:
    import rslm.gui._resize_handler as GlobalResizeHandler  # noqa: F401
except ImportError as e:
    raise e
