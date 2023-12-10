import typing as _tp

from led_interface.gui.backend._hw_interface import LedBackend as _LedBackend

LED_BACKEND: _tp.Optional[_LedBackend] = None


def configure_backend(
    config_file: str = "./hw_config.toml", simulate_hardware: bool = True
) -> None:
    global LED_BACKEND
    if not LED_BACKEND:
        LED_BACKEND = _LedBackend(
            config_file=config_file, simulate_hardware=simulate_hardware
        )
