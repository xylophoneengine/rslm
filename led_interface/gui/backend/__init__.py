import os as _os
import typing as _tp

from led_interface.gui.backend._hw_interface import LedBackend as _LedBackend
from led_interface.led_command_lib import deserialize_generic_command_program
from led_interface.macros import InitLeds as _InitLeds

LED_BACKEND: _tp.Optional[_LedBackend] = None


def configure_backend(
    config_file: str = "./hw_config.toml",
    simulate_hardware: bool = True,
    playlist_xml: _tp.Optional[str] = None,
) -> None:
    global LED_BACKEND
    if not LED_BACKEND:
        LED_BACKEND = _LedBackend(
            config_file=config_file, simulate_hardware=simulate_hardware
        )
        LED_BACKEND.cmd_executor.start_processing_thread()
        LED_BACKEND._execute_cmd(_InitLeds(preconstruct=True))

        if not playlist_xml:
            return

        if not _os.path.exists(playlist_xml):
            return

        LED_BACKEND._set_playlist(deserialize_generic_command_program(playlist_xml))


def kill_backend() -> None:
    global LED_BACKEND
    if LED_BACKEND:
        LED_BACKEND.cmd_player.stop()
        LED_BACKEND.cmd_executor.stop_processing_thread()
        LED_BACKEND = None
