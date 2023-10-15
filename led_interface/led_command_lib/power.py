"""
    functional power command classes are defined here
"""
import logging
import re
from typing import Any, List, Optional

from led_interface.led_command_lib import GenericCommand

logging.getLogger(__name__).addHandler(logging.NullHandler())

CONFIG_SECTION_ID: str = "POWER"


class BasePowerCommand(GenericCommand):
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = [],
        needs_gamemode: bool = False,
    ):
        super().__init__(base_command, ordered_param_name_list, needs_gamemode)
        self._config_section_name = CONFIG_SECTION_ID


class PowerStatus(BasePowerCommand):
    """
    this class wraps the 'power status' command.

    results are stored in a structured dictionary:
    ```
    {
        "msg": str,  # unparsed return value from hardware
        "PSU X": str,  # status of PSU X. this entry may appear multiple times
        "Board X": {  # contains status of board X. may appear multiple times
            "V_LED X": str  # status of V_LED X. may appear multiple times
        }
    }
    ```
    """

    def __init__(self):
        super().__init__("power status", [])

    def _parse_cmd_result(self, msg: str) -> None:
        assert msg

        self._hw_return_val = msg
        self._hw_return_val_dict = {"msg": msg}

        # check board activity
        matches: List[Any] = re.findall(
            pattern=r"PSU (?P<psu>.):\s+(?P<status>\w+)", string=msg
        )
        assert matches
        for match in matches:
            self._hw_return_val_dict[f"PSU {match[0]}"] = match[1]

        # check individual boards
        matches: List[Any] = re.split(pattern=r"Board (?P<board>\d+):", string=msg)[1:]

        try:
            matches = [(matches[i], matches[i + 1]) for i in range(0, len(matches), 2)]
        except IndexError:
            # handle unexpected formatting
            raise AssertionError("Unable to parse HW-response")

        assert matches
        for match in matches:
            self._hw_return_val_dict[f"Board {match[0]}"] = {}

            # power
            _match: Optional[re.Match] = re.search(
                pattern=r"Power:\s(?P<power>\w+)", string=match[1]
            )
            assert _match
            assert _match.group("power")
            self._hw_return_val_dict[f"Board {match[0]}"]["power"] = _match.group(
                "power"
            )

            # vleds status
            _matches: List[Any] = re.findall(
                pattern=r"V_LED (?P<vLedId>\w): (?P<status>\w+)", string=match[1]
            )
            for _ in _matches:
                self._hw_return_val_dict[f"Board {match[0]}"][f"V_LED {_[0]}"] = _[1]

        self._execution_successful_flag.set()


class PowerHssOff(BasePowerCommand):
    def __init__(self):
        super().__init__("power hss off", [])

    def _parse_cmd_result(self, msg: str) -> None:
        assert msg
        super()._parse_cmd_result(msg)
        if "ok" not in msg:
            self._execution_successful_flag.clear()


class PowerHss(BasePowerCommand):
    def __init__(self):
        super().__init__("power hss", ["board", "switch"], True)
        self.board: Optional[int] = None
        self.switch: Optional[int] = None

    def _parse_cmd_result(self, msg: str) -> None:
        assert msg
        super()._parse_cmd_result(msg)
        _msg: str = msg.replace("\n", "").replace("\r", "").replace(" ", "")
        if "ok" not in _msg:
            self._execution_successful_flag.clear()
            return

        if "wrongboardorswitch" in _msg or "wrongargument" in _msg:
            self._execution_successful_flag.clear()
            return

        raise AssertionError(f"Unexpected hardware return value: '{msg}'")
