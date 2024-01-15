import logging
import os
import sys
import time
from typing import Iterable, List, Optional, Type, Union

logging.getLogger(__name__).addHandler(logging.NullHandler())
logging.basicConfig(level=logging.INFO)


sys.path.append(os.getcwd())
try:
    from rslm import (
        BaseHardwareSimulatorClass,
        CmdExecutor,
        LedControl,
        hw_response_simulator,
    )
    from rslm.led_command_lib import CommandBuilder, GenericCommand
    from rslm.led_command_lib.fake_test_lib import FakeCommand
except ImportError as ie:
    print("import error")
    raise ie

SIMULATE_ONLY: bool = not True
SIMCLASS_A: Type[GenericCommand] = FakeCommand
SIMCLASS_A_params: Iterable = [12]
TOTAL_CMDS: int = 100


class SimulatedHardware(BaseHardwareSimulatorClass):
    def close_port(self):
        ...

    def execute(
        self,
        cmd_str: Union[str, List[str]],
    ) -> Optional[Union[str, List[Optional[str]]]]:
        ...


def main(executor: CmdExecutor):
    executor.start_processing_thread()

    ledControl = LedControl(cmd_executor=executor)

    if not SIMULATE_ONLY:
        cmd: List[GenericCommand] = [
            CommandBuilder.tec_status() for i in range(TOTAL_CMDS)
        ]
    else:
        cmd: List[GenericCommand] = [
            SIMCLASS_A(*SIMCLASS_A_params) for i in range(TOTAL_CMDS)
        ]

    ledControl.execute_pre_constructed_cmd(
        # first command execution flushes serial buffers and always takes up around 1 second
        SIMCLASS_A(*SIMCLASS_A_params)
        if SIMULATE_ONLY
        else CommandBuilder.info()
    )

    a = time.perf_counter()
    ledControl.execute_pre_constructed_cmd(cmd)
    a = time.perf_counter() - a

    borked_counter = 0

    for _c in cmd:
        try:
            assert _c.was_executed(), "1"
            assert _c.execution_successful(), "2"
            assert _c.get_cmd_result_as_dict(), "3"
            assert _c.get_cmd_result_as_str(), "4"
            # if SIMULATE_ONLY:
            #     continue
            # print(_c.get_cmd_result_as_dict())
            # assert _c.get_cmd_result_as_dict() == {
            #     "msg": "\nSoftware version: 0.2.0-simulation\r\n\n# ",
            #     "major": "0",
            #     "minor": "2",
            #     "patch": "0",
            #     "sim": True,
            # }
        except AssertionError as e:
            print(e)
            borked_counter += 1

    executor.stop_processing_thread()

    print(f"\n\n\nReceived Results after {a} seconds.")
    if SIMULATE_ONLY:
        print(
            f"Time per command: {a / TOTAL_CMDS}s / {200 / 115200}s (avg. / upper speed limit)"
        )
    else:
        print(f"Time per command: {a / TOTAL_CMDS}s")
    print(f"{TOTAL_CMDS - borked_counter}/{TOTAL_CMDS} successful")
    return


if __name__ == "__main__":
    executor = CmdExecutor(
        hw_interface=SimulatedHardware() if SIMULATE_ONLY else None,
        hw_response_callable=hw_response_simulator if SIMULATE_ONLY else None,
        config_file="./hw_config.toml",
    )
    try:
        main(executor=executor)
        executor.stop_processing_thread()
    except KeyboardInterrupt:
        print("Received KeyboardInterrupt. Now shutting down.")
        executor.stop_processing_thread()
        sys.exit(-1)
