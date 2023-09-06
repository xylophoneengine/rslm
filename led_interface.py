import threading
from queue import Queue, Empty
from time import sleep
import logging
from typing import Any, Optional, Callable
from led_command_lib import GenericCommand
import led_command_lib.led as led_cmds
import led_command_lib.common as common_cmds
import led_command_lib.power as power_cmds


logging.getLogger(__name__).addHandler(logging.NullHandler())


class HWInterface:
    ...


def execute_command(hw: HWInterface, cmd: GenericCommand) -> None:
    try:
        raise NotImplementedError()
    except KeyboardInterrupt as _k:
        logging.info("Encountered KeyboardInterrupt.")
        raise _k
    except Exception as e:
        logging.exception("Encountered unexpected Exception.")
        raise e


class CmdExecutor:
    def __init__(
            self,
            hw_interface: Optional[HWInterface] = None,
            hw_response_callable: Callable = execute_command,
            daemon_mode: bool = False,
            config_file: str = "./hw_config.toml"
    ):
        GenericCommand.read_config(config_path=config_file)
        self.hw: HWInterface = hw_interface if hw_interface else HWInterface()
        self.hw_response_callable: Callable = hw_response_callable
        self.input_queue: Queue[GenericCommand] = Queue()
        # self.output_queue: Queue[GenericCommand] = Queue()
        self.thread: Optional[threading.Thread] = None
        self.running: bool = False
        self.processing_done: threading.Event = threading.Event()
        self.is_deamon: bool = daemon_mode

    def process_generic_command(self, cmd: GenericCommand) -> None:
        logging.debug(
            "Now processing command %s: '%s'",
            cmd.uuid,
            str(cmd)
        )
        try:
            self.hw_response_callable(self.hw, cmd)
        except KeyboardInterrupt as _k:
            raise _k
        except Exception as e:
            raise e

    def process_generic_commands(self) -> None:
        try:
            while self.running:
                # if not self.input_queue.empty():
                try:
                    cmd: GenericCommand = self.input_queue.get(block=True, timeout=1)
                    if cmd.timed_out.is_set():
                        continue
                    self.process_generic_command(cmd)
                    with cmd.lock:
                        cmd.lock.notify()
                except Empty:
                    pass
            self.processing_done.set()
        except KeyboardInterrupt as _k:
            logging.error("Encountered KeyboardInterrupt. Now shutting down.")
            self.running = False
            self.processing_done.set()
            self.stop_processing_thread()
            raise _k
        except Exception as _e:
            logging.exception("Encountered unexpected Exception. Now shutting down.")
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
            logging.error("Encountered KeyboardInterrupt. Now shutting down.")
            raise _k
        except Exception as _e:
            logging.exception("Encountered unexpected Exception. Now shutting down.")
            self.stop_processing_thread()
            raise _e

    def stop_processing_thread(self) -> None:
        """
            waits for thread to join and cleans up.
        """
        logging.debug("Killing CommandExecutor in 2 seconds")
        sleep(2)
        if self.is_deamon or self.running is False:
            return
        logging.debug("Now killing CommandExecutor")
        try:
            self.running = False
            # wait for last cmd to finish processing
            self.processing_done.wait()
            self.thread.join()
            self.thread = None
            # flush input queue
            self.input_queue: Queue[str] = Queue()
        except KeyboardInterrupt as _k:
            logging.info("Encountered KeyboardInterrupt during shutdown.")
            logging.info("Proceeding to shutdown safely.")
            self.running = False
            self.processing_done.set()
            self.thread.join()
            self.thread = None
            self.input_queue: Queue[str] = Queue()
            raise _k
        except Exception as _e:
            logging.exception("Encountered unexpected Exception.")
            raise _e


def __command_execution_thread(
    processor: CmdExecutor,
    cmd: GenericCommand
) -> None:
    try:
        processor.input_queue.put(cmd)
        with cmd.lock:
            timeout_occured: bool = not cmd.lock.wait(timeout=15)
        if not timeout_occured:
            logging.debug(
                """
    Command execution successful.
    ID: %s
    Command: '%s'
    Result: '%s'""",
                cmd.uuid,
                str(cmd),
                cmd.get_cmd_result()
            )
        else:
            logging.error(
                """
    Command execution timed out.
    ID: %s
    Command: '%s'""",
                cmd.uuid,
                str(cmd)
            )
            cmd.timed_out.set()
            return
    except KeyboardInterrupt as _k:
        logging.info("Encountered KeyboardInterrupt during shutdown.")
        raise _k
    except Exception as e:
        logging.exception("Encountered unexpected Exception.")
        raise e


def create_command_execution_thread(
    processor: CmdExecutor,
    cmd: GenericCommand
) -> threading.Thread:
    return threading.Thread(
        target=__command_execution_thread,
        args=[processor, cmd],
        daemon=True
    )


class LedControl:
    def __init__(
        self,
        cmd_executor: CmdExecutor
    ):
        self.executor: CmdExecutor = cmd_executor

    def __execute_cmd(self, cmd: GenericCommand) -> Optional[GenericCommand]:
        try:
            cmd.is_valid()
        except (AssertionError, AttributeError) as e:
            logging.exception("LedConfig command not configured correctly")
            logging.critical(e)
        except Exception as e:
            logging.exception("Encountered unexpected exception.")
            raise e
        else:
            _t: threading.Thread = create_command_execution_thread(
                processor=self.executor,
                cmd=cmd
            )
            _t.start()
            _t.join()
            return cmd if cmd.get_cmd_result() else None

    def __execute_privileged_cmd(self, cmd: GenericCommand) -> Optional[GenericCommand]:
        try:
            assert self.game_mode(enter_gamemode=True) is not None
        except AssertionError:
            logging.critical("Unable to get elevated privileges.")
            return None
        return_val: Optional[GenericCommand] = self.__execute_cmd(cmd)
        try:
            assert self.game_mode(enter_gamemode=False) is not None
        except AssertionError:
            logging.critical("Unable to release elevated privileges.")
        return return_val

    def led_version(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedVersion()
        return self.__execute_cmd(cmd)

    def led_config(
        self,
        bus: int,
        addr: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedConfig()
        cmd.set_bus(bus)
        cmd.set_addr(addr)
        return self.__execute_cmd(cmd)

    def led_pwm(
        self,
        channel: int,
        duty: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedPwm()
        cmd.set_channel(channel)
        cmd.set_duty(duty)
        return self.__execute_cmd(cmd)

    def led_current(
        self,
        bus: int,
        addr: str,
        ch: str,
        current: int,
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedCurrent()
        cmd.set_bus(bus)
        cmd.set_addr(addr)
        cmd.set_ch(ch)
        cmd.set_current(current)
        return self.__execute_cmd(cmd)

    def led_driver_pwm(
        self,
        bus: int,
        addr: str,
        ch: str,
        value: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedDriverPwm()
        cmd.set_bus(bus)
        cmd.set_addr(addr)
        cmd.set_ch(ch)
        cmd.set_value(value)
        return self.__execute_privileged_cmd(cmd)

    def led_driver_dac(
        self,
        bus: int,
        addr: str,
        ch: str,
        value: Any
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedDriverDac()
        cmd.set_bus(bus)
        cmd.set_addr(addr)
        cmd.set_ch(ch)
        cmd.set_value(value)
        # TODO: find out which type value is
        return self.__execute_privileged_cmd(cmd)

    def led_enable(self, board: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedEnable()
        cmd.set_board(board)
        return self.__execute_privileged_cmd(cmd)

    def led_disable(self, board: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = led_cmds.LedDisable()
        cmd.set_board(board)
        return self.__execute_privileged_cmd(cmd)

    def info(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = common_cmds.Info()
        return self.__execute_cmd(cmd)

    def restart(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = common_cmds.Restart()
        return self.__execute_cmd(cmd)

    def stop(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = common_cmds.Stop()
        return self.__execute_cmd(cmd)

    def status_led(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = common_cmds.StatusLed()
        return self.__execute_cmd(cmd)

    def game_mode_status(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = common_cmds.GameModeStatus()
        return self.__execute_cmd(cmd)

    def game_mode(self, enter_gamemode: bool) -> Optional[GenericCommand]:
        cmd: GenericCommand = common_cmds.GameMode(enter_gamemode=enter_gamemode)
        return self.__execute_cmd(cmd)

    def power_status(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = power_cmds.PowerStatus()
        return self.__execute_cmd(cmd)
