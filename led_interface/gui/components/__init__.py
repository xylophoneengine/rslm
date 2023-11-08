import logging

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)

try:
    from led_interface.gui.components._playlist_viewer import (  # noqa: F401
        DraggableTrack,
        Playlist,
    )
except ImportError as e:
    raise e
