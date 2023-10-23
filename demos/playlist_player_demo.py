import logging
import os
import sys
from time import sleep
from typing import Iterable, List, Optional, Type, Union

logging.getLogger(__name__).addHandler(logging.NullHandler())
logging.basicConfig(level=logging.INFO)


sys.path.append(os.getcwd())
try:
    from led_interface import (
        BaseHardwareSimulatorClass,
        CmdExecutor,
        CommandBuilder,
        CommandPlayer,
        GenericCommand,
        hw_response_simulator,
    )
    from led_interface.led_command_lib.fake_test_lib import FakeCommand
except ImportError as ie:
    print("import error")
    raise ie

SIMULATE_ONLY: bool = True
SIMCLASS_A: Type[GenericCommand] = FakeCommand
SIMCLASS_A_params: Iterable = [12]
TOTAL_CMDS: int = 10
CMD_DELAY: int = 1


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

    if not SIMULATE_ONLY:
        cmd: List[GenericCommand] = [
            CommandBuilder.info(delay_seconds=CMD_DELAY) for i in range(TOTAL_CMDS)
        ]
    else:

        def _create_cmd() -> GenericCommand:
            cmd: GenericCommand = SIMCLASS_A(*SIMCLASS_A_params)
            cmd.delay_seconds = CMD_DELAY
            return cmd

        cmd: List[GenericCommand] = [_create_cmd() for i in range(TOTAL_CMDS)]

    player: CommandPlayer = CommandPlayer(
        cmds=cmd, executor=executor, repeat=False, retries=2
    )

    player.play()
    # it is important to note, that the player does not keep the thread alive.
    while player.is_playing():
        sleep(1)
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
