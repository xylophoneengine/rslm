import os
import sys
import logging
import time
from typing import List, Union


sys.path.append(os.getcwd())
try:
    from led_command_lib import GenericCommand, GenericCommandBuilder
    from led_interface import CmdExecutor, LedControl
except ImportError:
    sys.exit(-1)


logging.getLogger(__name__).addHandler(logging.NullHandler())
logging.basicConfig(level=logging.DEBUG)


def print_cmd_result(cmds: Union[GenericCommand, List[GenericCommand]]):
    def __single(cmd):
        assert isinstance(cmd, GenericCommand)
        if not cmd.get_cmd_result_as_dict():
            print("Execution failed")
        else:
            print(cmd.get_cmd_result_as_dict())

    def __multiple(cmd):
        if isinstance(cmd, GenericCommand):
            __single(cmd)
            return
        assert isinstance(cmd, list)
        for _c in cmd:
            if isinstance(_c, GenericCommand):
                __single(_c)
            elif isinstance(_c, list):
                __multiple(_c)

    __multiple(cmds)


executor = CmdExecutor(
    # hw_response_callable=hw_response_simulator,
    config_file="./hw_config.toml"
)

executor.start_processing_thread()

ledControl = LedControl(cmd_executor=executor)

total_cmds: int = 100

cmd: List[GenericCommand] = [GenericCommandBuilder.info() for i in range(total_cmds)]

a = time.perf_counter()
ledControl.execute_pre_constructed_cmd(cmd)
a = time.perf_counter() - a

borked_counter = 0

for _c in cmd:
    try:
        assert _c.was_executed()
        assert _c.execution_successful()
        assert _c.get_cmd_result_as_dict() == {
            "msg": "\nSoftware version: 0.2.0-simulation\r\n\n# ",
            "major": "0",
            "minor": "2",
            "patch": "0",
            "sim": True,
        }
    except AssertionError:
        borked_counter += 1

executor.stop_processing_thread()

print(f"\n\n\nReceived Results after {a} seconds")
print(f"{total_cmds - borked_counter}/{total_cmds} successful")
