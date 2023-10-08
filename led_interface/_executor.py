import logging
import sys
import threading
from os.path import isfile
from queue import Empty, Queue
from time import sleep
from typing import Callable, List, Optional, Tuple, Union

import tomllib_python311
from led_interface.__sigint_handling import SIGINT_RECEIVED
from led_interface._hw_interface import (
    BaseHardwareSimulatorClass,
    HWInterface,
    execute_command,
)
from led_interface.led_command_lib import GenericCommand

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)

# this constant is the section name in which the hardware configuration is stored
# take a look at the default toml file for more information
HARDWARE_CONFIG_SECTION: str = "HARDWARE_INFO"


class CmdExecutor:
    def __init__(
        self,
        hw_interface: Optional[BaseHardwareSimulatorClass] = None,
        hw_response_callable: Optional[Callable] = None,
        daemon_mode: bool = False,
        config_file: str = "./hw_config.toml",
    ):
        if not isfile(config_file):
            LOGGER.critical("The config file '%s' does not exist.", config_file)
            LOGGER.critical(
                "A default config will be created in the current working directory.",
                config_file,
            )
            with open("./hw_config.toml", "w") as default_config:
                from led_interface._default_hw_config import DEFAULT_HW_CONFIG_TOML

                default_config.write(DEFAULT_HW_CONFIG_TOML)
            LOGGER.critical(
                "Please review the generated config and restart this script."
            )
            sys.exit(-1)

        GenericCommand.read_config(config_path=config_file)
        self.hw: BaseHardwareSimulatorClass = (
            hw_interface
            if hw_interface
            else HWInterface(
                tomllib_python311.load(open(config_file, "rb"))[  # type: ignore
                    HARDWARE_CONFIG_SECTION
                ]
            )
        )
        self.hw_response_callable: Callable = (
            hw_response_callable if hw_response_callable else execute_command
        )
        self.input_queue: Queue[Union[GenericCommand, List[GenericCommand]]] = Queue()
        # self.output_queue: Queue[GenericCommand] = Queue()
        self.thread: Optional[threading.Thread] = None
        self.running: bool = False
        self.processing_done: threading.Event = threading.Event()
        self.is_deamon: bool = daemon_mode

    def process_generic_command(self, cmd: GenericCommand) -> None:
        if LOGGER_INFO_ENABLED:
            LOGGER.info("Now processing command %s: '%s'", cmd.uuid, str(cmd))
        try:
            self.hw_response_callable(self.hw, cmd)
        except KeyboardInterrupt as _k:
            raise _k
        except Exception as e:
            raise e

    def __process_generic_commands(self) -> None:
        def __single(_cmd: GenericCommand):
            if _cmd.timed_out.is_set():  # TODO implement timeout behaviour
                return
            if SIGINT_RECEIVED.is_set():
                LOGGER.critical("Received SIGINT. Now terminating.")
                return
            try:
                self.process_generic_command(_cmd)
                with _cmd.lock:
                    _cmd.lock.notify()
            except KeyboardInterrupt as _k:
                raise _k

        def __multiple(_cmds: List[GenericCommand]):
            for _cmd in _cmds:
                if SIGINT_RECEIVED.is_set():
                    LOGGER.critical("Received SIGINT. Now terminating.")
                    return
                if isinstance(_cmd, GenericCommand):
                    __single(_cmd)
                elif isinstance(_cmd, list):
                    __multiple(_cmd)
                else:
                    raise TypeError(
                        "Only GenericCommands and List[GenericCommand] are supported."
                    )

        while self.running:
            # if not self.input_queue.empty():
            try:
                cmd: Union[GenericCommand, List[GenericCommand]] = self.input_queue.get(
                    block=True, timeout=1
                )
                # TODO implement proper timeout behaviour
                if isinstance(cmd, GenericCommand):
                    __single(cmd)
                elif isinstance(cmd, list):
                    __multiple(cmd)
                else:
                    raise TypeError(
                        "Only GenericCommands and List[GenericCommand] are supported."
                    )
            except Empty:
                pass
            except KeyboardInterrupt as _k:
                LOGGER.error("Encountered KeyboardInterrupt. Now shutting down.")
                self.running = False
                self.processing_done.set()
                self.stop_processing_thread()
                raise _k
            except Exception as _e:
                LOGGER.exception("Encountered unexpected Exception. Now shutting down.")
                self.running = False
                self.processing_done.set()
                self.stop_processing_thread()
                raise _e
        self.processing_done.set()

    def start_processing_thread(self) -> None:
        try:
            self.running = True
            self.thread = threading.Thread(target=self.__process_generic_commands)
            self.thread.setDaemon(self.is_deamon)
            self.thread.start()
        except KeyboardInterrupt as _k:
            LOGGER.error("Encountered KeyboardInterrupt. Now shutting down.")
            raise _k
        except Exception as _e:
            LOGGER.exception("Encountered unexpected Exception. Now shutting down.")
            self.stop_processing_thread()
            raise _e

    def stop_processing_thread(self) -> None:
        """
        waits for thread to join and cleans up.
        """
        try:
            if LOGGER_DEBUG_ENABLED:
                LOGGER.debug("Killing CommandExecutor in 2 seconds")
            sleep(2)
            self.hw.close_port()
            if self.is_deamon or self.running is False:
                return
            if LOGGER_DEBUG_ENABLED:
                LOGGER.debug("Now killing CommandExecutor")

            self.running = False
            # wait for last cmd to finish processing
            self.processing_done.wait()
            if self.thread:
                self.thread.join()
                self.thread = None
            # flush input queue
            self.input_queue = Queue()
        except KeyboardInterrupt as _k:
            LOGGER.critical("Encountered KeyboardInterrupt during shutdown.")
            LOGGER.critical("Proceeding to shutdown safely.")
            self.running = False
            self.processing_done.set()
            if self.thread:
                self.thread.join()
                self.thread = None
            self.input_queue = Queue()
            raise _k
        except Exception as _e:
            LOGGER.exception("Encountered unexpected Exception.")
            raise _e


def _command_execution_thread(
    processor: CmdExecutor, cmd: Union[GenericCommand, List[GenericCommand]]
) -> None:
    def __single(cmd: GenericCommand):
        with cmd.lock:
            processor.input_queue.put(cmd)
            timeout_occured: bool = not cmd.lock.wait(timeout=1)
        if not timeout_occured:
            if LOGGER_INFO_ENABLED:
                LOGGER.debug(
                    """
    Command execution successful.
    ID: %s
    Command: '%s'
    Result: '%s'""",
                    cmd.uuid,
                    str(cmd),
                    cmd.get_cmd_result_as_str(),
                )
        else:
            LOGGER.error(
                """
    Command execution timed out.
    ID: %s
    Command: '%s'""",
                cmd.uuid,
                str(cmd),
            )
            cmd.timed_out.set()
            return

    def __multiple(_cmds: Union[GenericCommand, List[GenericCommand]]):
        if isinstance(_cmds, GenericCommand):
            __single(_cmds)
            return
        assert isinstance(_cmds, list), f"Expectedt list. Got '{type(_cmds)}'."
        for _cmd in _cmds:
            if isinstance(_cmd, GenericCommand):
                __single(_cmd)
            elif isinstance(_cmd, list):
                __multiple(_cmd)
            else:
                raise TypeError(
                    "Only GenericCommands and List[GenericCommand] are supported."
                )

    try:
        # processor.input_queue.put(cmd)
        __multiple(cmd)
    except KeyboardInterrupt as _k:
        if LOGGER_INFO_ENABLED:
            LOGGER.info("Encountered KeyboardInterrupt during shutdown.")
        raise _k
    except Exception as e:
        LOGGER.exception("Encountered unexpected Exception.")
        raise e


# def create_command_execution_thread(
#     processor: CmdExecutor, cmd: Union[GenericCommand, List[GenericCommand]]
# ) -> threading.Thread:
#     _t: threading.Thread = threading.Thread(
#         target=_command_execution_thread, args=[processor, cmd], daemon=True
#     )
#     _t.setDaemon(True)
#     return _t


class CommandPlayer:
    """
    This class is to be used in combination with a ```CmdExecutor``` to execute ```GenericCommands```
    like songs in a playlist.

    TODO: implement
    """

    def __init__(
        self,
        cmds: List[Union[GenericCommand, List[GenericCommand]]],  # the commands to play
        executor: CmdExecutor,  # the CmdExecutor to use to play commands
        repeat: bool = True,  # wether to repeat the passed playlist
    ) -> None:
        self.playlist: List[Union[GenericCommand, List[GenericCommand]]] = cmds
        self.player: CmdExecutor = executor
        self.repeat: bool = repeat
        self.next_track: Union[GenericCommand, List[GenericCommand]] = self.playlist[0]
        self.next_track_id: int = 0

    def play(self) -> None:
        ...

    def pause(self) -> None:
        ...

    def stop(self) -> None:
        ...

    def next(self) -> None:
        ...

    def previous(self) -> None:
        ...

    def next_command(self) -> Tuple[int, Union[GenericCommand, List[GenericCommand]]]:
        return self.next_track_id, self.next_track
