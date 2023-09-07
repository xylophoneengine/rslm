"""
    functional tec command classes are defined here
"""
from typing import List
from led_command_lib import GenericCommand
import logging

logging.getLogger(__name__).addHandler(logging.NullHandler())

CONFIG_SECTION_ID: str = "TEC"


class BaseTecCommand(GenericCommand):
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = ...,
        needs_gamemode: bool = False
    ):
        super().__init__(base_command, ordered_param_name_list, needs_gamemode)
        self.config_section_name = CONFIG_SECTION_ID


class Tec(BaseTecCommand):
    def __init__(self):
        super().__init__('tec')
        raise NotImplementedError("tec commands are currently not supported")

# TODO implement Tec commmands
