"""
    functional tec command classes are defined here
"""
import logging
import re
from typing import Dict, List, Optional, Union

from led_interface.led_command_lib import GenericCommand

logging.getLogger(__name__).addHandler(logging.NullHandler())

CONFIG_SECTION_ID: str = "TEC"


class BaseTecCommand(GenericCommand):
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = [],
        needs_gamemode: bool = False,
    ):
        super().__init__(base_command, ordered_param_name_list, needs_gamemode)
        self._config_section_name = CONFIG_SECTION_ID


class TecStatus(BaseTecCommand):
    def __init__(self):
        super().__init__("tec status", [])
        # raise NotImplementedError("tec commands are currently not supported")

    def _parse_cmd_result(self, msg: str) -> None:
        def __parse_tec_status(tec_status_str) -> Dict[str, Union[str, Dict[str, str]]]:
            output = {}
            _ = list(
                filter(None, re.split(pattern=r"(Board\s\d+)", string=tec_status_str))
            )
            if _[0] == "\n":
                _ = _[1:]
            tec_by_board = None
            try:
                tec_by_board = [(_[i], _[i + 1]) for i in range(0, len(_), 2)]
            except IndexError:
                # handle unexpected formatting
                raise AssertionError("Unable to parse HW-response")

            for _ in tec_by_board:
                info_dict = {}
                board_name = _[0]
                board_info = _[1]

                for entry in ["TEC FW-Version", "TEC state"]:
                    match = re.search(entry + r":\s*(?P<result>.*)", board_info)
                    assert match
                    result = match.group("result")
                    assert result
                    info_dict[entry] = result.replace("\r", "").replace("\n", "")

                board_by_channel = list(
                    filter(None, re.split(pattern=r"(Channel\s\d+)", string=board_info))
                )[1:]
                try:
                    board_by_channel = [
                        (board_by_channel[i], board_by_channel[i + 1])
                        for i in range(0, len(board_by_channel), 2)
                    ]
                except IndexError:
                    # handle unexpected formatting
                    raise AssertionError("Unable to parse HW-response")

                for channel in board_by_channel:
                    channel_dict = {}
                    for entry in [
                        r"LED temp \(wanted\)",
                        r"LED temp \(current\)",
                        "Heatsink temp",
                        "Fan speed",
                    ]:
                        match = re.search(entry + r":\s*(?P<result>.*)", channel[1])
                        assert match
                        result = match.group("result")
                        assert result
                        channel_dict[entry.replace("\\", "")] = result.replace(
                            "\r", ""
                        ).replace("\n", "")
                    info_dict[channel[0]] = channel_dict

                output[board_name] = info_dict
            return output

        self._hw_return_val = msg
        self._hw_return_val_dict = __parse_tec_status(tec_status_str=msg)
        self._hw_return_val_dict["msg"] = msg
        self._execution_successful_flag.set()


class TecTemp(BaseTecCommand):
    def __init__(self):
        super().__init__("tec temp", ["board", "ch", "temp"])
        self.board: Optional[int] = None
        self.ch: Optional[str] = None
        self.temp: Optional[int] = None

    def _parse_cmd_result(self, msg: str) -> None:
        assert msg
        super()._parse_cmd_result(msg)
        _msg: str = msg.replace("\n", "").replace("\r", "").replace(" ", "")
        if "notok" in _msg:
            self._execution_successful_flag.clear()
        elif "ok" in _msg:
            self._execution_successful_flag.set()
        else:
            raise AssertionError(f"Unexpected hardware return value: '{msg}'")


class TecStart(BaseTecCommand):
    def __init__(self):
        super().__init__("tec start", [], True)

    def _parse_cmd_result(self, msg: str) -> None:
        assert msg
        super()._parse_cmd_result(msg)
        _msg: str = msg.replace("\n", "").replace("\r", "").replace(" ", "")
        if "notok" in _msg:
            self._execution_successful_flag.clear()
        elif "ok" in _msg:
            self._execution_successful_flag.set()
        else:
            raise AssertionError(f"Unexpected hardware return value: '{msg}'")


class TecStop(BaseTecCommand):
    def __init__(self):
        super().__init__("tec stop", [], True)

    def _parse_cmd_result(self, msg: str) -> None:
        assert msg
        super()._parse_cmd_result(msg)
        _msg: str = msg.replace("\n", "").replace("\r", "").replace(" ", "")
        if "notok" in _msg:
            self._execution_successful_flag.clear()
        elif "ok" in _msg:
            self._execution_successful_flag.set()
        else:
            raise AssertionError(f"Unexpected hardware return value: '{msg}'")
