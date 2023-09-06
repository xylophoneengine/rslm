"""
    functional led command classes are defined here
"""
from typing import List, Any
from led_command_lib import GenericCommand
import logging

logging.getLogger(__name__).addHandler(logging.NullHandler())

CONFIG_SECTION_ID: str = "LED"


class BaseLedCommand(GenericCommand):
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = ...,
        needs_gamemode: bool = False
    ):
        super().__init__(base_command, ordered_param_name_list, needs_gamemode)
        self.config_section_name = CONFIG_SECTION_ID


class LedVersion(BaseLedCommand):
    def __init__(self):
        super().__init__('led version', [])


class LedConfig(BaseLedCommand):
    def __init__(self):
        super().__init__('led config', ['bus', 'addr'])
        self.bus: int = None
        self.addr: str = None


class LedPwm(BaseLedCommand):
    def __init__(self):
        super().__init__('led pwm', ['channel', 'duty'])
        self.channel: int = None
        self.duty: int = None


class LedCurrent(BaseLedCommand):
    def __init__(self):
        super().__init__('led current', ['bus', 'addr', 'ch', 'current'])
        self.bus: int = None
        self.addr: str = None
        self.ch: str = None
        self.current: int = None


class LedDriverPwm(BaseLedCommand):
    def __init__(self):
        super().__init__(
            'led driver pwm',
            ['bus', 'addr', 'ch', 'value'],
            needs_gamemode=True
        )
        self.bus: int = None
        self.addr: str = None
        self.ch: str = None
        self.value: Any = None


class LedDriverDac(BaseLedCommand):
    def __init__(self):
        super().__init__(
            'led driver dac',
            ['bus', 'addr', 'ch', 'value'],
            needs_gamemode=True
        )
        self.bus: int = None
        self.addr: str = None
        self.ch: str = None
        self.value: Any = None
        # TODO: find out which type value is


class LedEnable(BaseLedCommand):
    def __init__(self):
        super().__init__(
            'led enable',
            ['board'],
            needs_gamemode=True
        )
        self.board: int = None


class LedDisable(BaseLedCommand):
    def __init__(self):
        super().__init__(
            'led disable',
            ['board'],
            needs_gamemode=True
        )
        self.board: int = None
