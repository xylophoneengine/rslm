"""
    fake commands for testing purposes are defined here
"""
from typing import List
from led_command_lib import GenericCommand
import logging

logging.getLogger(__name__).addHandler(logging.NullHandler())

CONFIG_SECTION_ID: str = "FAKE"


class BaseFakeCommand(GenericCommand):
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = ...,
        needs_gamemode: bool = False
    ):
        super().__init__(base_command, ordered_param_name_list, needs_gamemode)
        self.config_section_name = CONFIG_SECTION_ID


class FakeCommand(BaseFakeCommand):
    def __init__(self):
        super().__init__('fake command', ['string', 'integer', 'float_val', 'bool_val'])
        self.string: str = None
        self.integer: int = None
        self.float_val: float = None
        self.bool_val: bool = None


class FakeCustomCommand(BaseFakeCommand):
    def __init__(self):
        super().__init__('fake custom_command', ['string', 'integer'])
        self.string: str = None
        self.integer: int = None
