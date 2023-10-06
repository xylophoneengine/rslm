import logging
from led_interface.led_command_lib import GenericCommand
import tomllib_python311
from led_interface._hw_interface import (
    BaseHardwareSimulatorClass,
    HWInterface,
    execute_command,
)
import threading
from queue import Queue, Empty
from time import sleep
from typing import List, Optional, Callable, Union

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
        if LOGGER_DEBUG_ENABLED:
            LOGGER.debug("Now processing command %s: '%s'", cmd.uuid, str(cmd))
        try:
            self.hw_response_callable(self.hw, cmd)
        except KeyboardInterrupt as _k:
            raise _k
        except Exception as e:
            raise e

    def process_generic_commands(self) -> None:
        def __single(_cmd: GenericCommand):
            if _cmd.timed_out.is_set():
                return
            self.process_generic_command(_cmd)
            with _cmd.lock:
                _cmd.lock.notify()

        def __multiple(_cmds: List[GenericCommand]):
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
            while self.running:
                # if not self.input_queue.empty():
                try:
                    cmd: Union[
                        GenericCommand, List[GenericCommand]
                    ] = self.input_queue.get(block=True, timeout=1)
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
            self.processing_done.set()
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

    def start_processing_thread(self) -> None:
        try:
            self.running = True
            self.thread = threading.Thread(target=self.process_generic_commands)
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
        if LOGGER_DEBUG_ENABLED:
            LOGGER.debug("Killing CommandExecutor in 2 seconds")
        sleep(2)
        self.hw.close_port()
        if self.is_deamon or self.running is False:
            return
        if LOGGER_DEBUG_ENABLED:
            LOGGER.debug("Now killing CommandExecutor")
        try:
            self.running = False
            # wait for last cmd to finish processing
            self.processing_done.wait()
            if self.thread:
                self.thread.join()
                self.thread = None
            # flush input queue
            self.input_queue = Queue()
        except KeyboardInterrupt as _k:
            if LOGGER_INFO_ENABLED:
                LOGGER.info("Encountered KeyboardInterrupt during shutdown.")
                LOGGER.info("Proceeding to shutdown safely.")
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


def __command_execution_thread(
    processor: CmdExecutor, cmd: Union[GenericCommand, List[GenericCommand]]
) -> None:
    def __single(cmd: GenericCommand):
        with cmd.lock:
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
        processor.input_queue.put(cmd)
        __multiple(cmd)
    except KeyboardInterrupt as _k:
        if LOGGER_INFO_ENABLED:
            LOGGER.info("Encountered KeyboardInterrupt during shutdown.")
        raise _k
    except Exception as e:
        LOGGER.exception("Encountered unexpected Exception.")
        raise e


def create_command_execution_thread(
    processor: CmdExecutor, cmd: Union[GenericCommand, List[GenericCommand]]
) -> threading.Thread:
    return threading.Thread(
        target=__command_execution_thread, args=[processor, cmd], daemon=True
    )
