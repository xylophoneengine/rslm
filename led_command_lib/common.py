"""
    command command classes are defined here
"""
from typing import List
from led_command_lib import GenericCommand
import logging

logging.getLogger(__name__).addHandler(logging.NullHandler())

CONFIG_SECTION_ID: str = "COMMON"


class BaseCommonCommand(GenericCommand):
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = ...,
        needs_gamemode: bool = False
    ):
        super().__init__(base_command, ordered_param_name_list, needs_gamemode)
        self.config_section_name = CONFIG_SECTION_ID


class Info(BaseCommonCommand):
    """
        python wrapper for the 'info' command
        'info' command returns the software revision
    """
    def __init__(self):
        super().__init__('info', [])


class Restart(BaseCommonCommand):
    """
        python wrapper for the 'restart' command
        'restart' resets and reboots HW. All HW-outputs are switched off.
    """
    def __init__(self):
        super().__init__('restart', [])


class Stop(BaseCommonCommand):
    """
    python wrapper for the 'stop' command
    'stop' turns all VLED-voltages off and deactivates all LED-drivers
    """
    def __init__(self):
        super().__init__('stop', [])


class StatusLed(BaseCommonCommand):
    """
    python wrapper for the 'statusled test' command
    'statusled test' turns all LEDs on for 2 seconds.
    Afterwards previous LED-state is recovered
    """
    def __init__(self):
        super().__init__('statusled test', [])


class GameModeStatus(BaseCommonCommand):
    """
        python wrapper for the 'gamemode' status command.
        returns if device access is currently privileged
    """
    def __init__(self):
        super().__init__(
            base_command="gamemode",
            ordered_param_name_list=[]
        )


class GameMode(BaseCommonCommand):
    """
    python wrapper for the 'gamemode' command
    'gamemode 0' exit privileged mode
    'gamemode 1' enter privileged mode
    """
    def __init__(
        self,
        enter_gamemode: bool = False
    ):
        super().__init__('gamemode', ['enter_gamemode'])
        self.enter_gamemode: bool = enter_gamemode

    def to_str(self):
        """Overrides GenericCommand.to_str()
            creates string representation of this command"""
        return f"gamemode {'1' if self.enter_gamemode else '0'}"
