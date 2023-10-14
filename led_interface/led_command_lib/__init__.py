import logging

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


try:
    from led_interface.led_command_lib._generic_command import (  # noqa: F401
        GenericCommand,
        reset_execution_state,
    )
except ImportError as e:
    raise e

try:
    from led_interface.led_command_lib._serialization import (  # noqa: F401
        deserialize_generic_command_program,
        serialize_generic_command_program,
    )
except ImportError as e:
    raise e

try:
    from led_interface.led_command_lib._command_builder import (  # noqa: F401
        CommandBuilder,
    )
except ImportError as e:
    raise e
