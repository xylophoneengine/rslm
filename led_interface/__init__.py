import logging

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


try:
    from led_interface._executor import CmdExecutor  # noqa: F401
except ImportError as e:
    raise e

try:
    from led_interface._hw_interface import (  # noqa: F401
        BaseHardwareSimulatorClass,
        HWInterface,
        execute_command,
        hw_response_simulator,
    )
except ImportError as e:
    raise e


try:
    from led_interface._helper_classes import LedControl  # noqa: F401
except ImportError as e:
    raise e
