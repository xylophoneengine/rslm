import logging

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)
try:
    from led_interface.gui._main import start_gui  # noqa: F401
except ImportError as e:
    raise e

try:
    import led_interface.gui._resize_handler as GlobalResizeHandler  # noqa: F401
except ImportError as e:
    raise e
