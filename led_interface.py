from abc import ABC, abstractmethod
import logging
import random
import threading
from queue import Queue, Empty
from time import sleep
from typing import Any, Dict, List, Optional, Callable, Union
from led_command_lib import GenericCommand, GenericCommandBuilder
import serial
import tomllib_python311


logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)

# this constant is the section name in which the hardware configuration is stored
# take a look at the default toml file for more information
HARDWARE_CONFIG_SECTION: str = "HARDWARE_INFO"


class BaseHardwareSimulatorClass(ABC):
    @abstractmethod
    def close_port(self):
        ...

    @abstractmethod
    def execute(
        self,
        cmd_str: Union[str, List[str]],
    ) -> Optional[Union[str, List[Optional[str]]]]:
        ...


class HWInterface(BaseHardwareSimulatorClass):
    """
    This class is a serial wrapper based on the PySerial library.
    It is used in the project to send commands to the hardware and
    retrieve its responses.
    """

    def __init__(
        self,
        config_dict: Dict[str, Any]
        # a dictionary containing the configuration
        # just pass the HARDWARE_CONFIG_SECTION section from the toml config file as a dict
    ) -> None:
        # the serial port as a string. in linux '/dev/tty*' and in windows 'COM*'
        self.port_url: str = config_dict["port"]
        # the serial.Serial instance
        self.port: serial.Serial = serial.Serial(
            port=config_dict["port"],
            baudrate=config_dict["baudrate"],
            bytesize=config_dict["bytesize"],
            parity=config_dict["parity"],
            stopbits=config_dict["stopbits"],
            timeout=config_dict["read_timeout"],
            write_timeout=config_dict["write_timeout"],
        )  # port is opened by object creation
        # message encoding. most of the times its 'utf-8'
        self.encoding: str = config_dict["encoding"]
        # line feed character used by the device to terminate lines.
        self.LF: str = config_dict["line_terminator"]  # most likely '\r\n'
        # linefeed character length in bytes
        self.LF_len: int = len(bytes(self.LF, self.encoding))
        # termination character used by the hardware to indicate the end of a message
        # in engineering sample '# ' was used
        self.msg_terminator: str = config_dict["message_terminator"]
        # input buffer size of hardware in bytes
        # engineering sample had a buffer size of 8
        self.max_serial_buffer_size: int = config_dict["max_serial_buffer_size"]
        # close port. port is re-opened when used
        # self.port.close()

    def execute(
        self,
        cmd_str: Union[str, List[str]],
    ) -> Optional[Union[str, List[Optional[str]]]]:
        """
        writes the passed string to the serial port and returns the received message as a string
        throws Exceptions if something goes wrong.
        Error handling needs to be performed by the caller.
        """

        def __execute_single_str(cmd: str) -> Optional[str]:
            chunked_cmd: List[bytes] = [
                bytes(cmd[_i : _i + 8], self.encoding)
                for _i in range(0, len(cmd), self.max_serial_buffer_size)
            ]
            cmd_echo: str = ""
            for chunk in chunked_cmd:
                _actual_l: int = len(chunk)
                _l: Optional[int] = self.port.write(chunk)
                assert (
                    _l is not None
                ), "Expected number of written bytes. Received None."
                assert _l == len(
                    chunk
                ), f"Message was {_actual_l} bytes long, but {_l} were written."
                cmd_echo += self.port.read(_actual_l).decode(self.encoding)
            if cmd != cmd_echo:
                LOGGER.critical(
                    """
        Unknown error. Sent message and message confirmation are not identical.
        Sent Message: %s
        Received Message: '%s'""",
                    cmd,
                    cmd_echo,
                )
            assert (
                cmd == cmd_echo
            ), "Sent message and message confirmation are not identical."
            self.port.write(bytes(self.LF, self.encoding))  # execute command
            self.port.read(self.LF_len)
            answer: str = self.port.read_until(
                bytes(self.msg_terminator, self.encoding)
            ).decode(self.encoding)
            return answer

        def __execute_list_of_str(cmds: List[str]) -> List[Optional[str]]:
            return list(map(__execute_single_str, cmds))

        try:
            if not self.port.is_open:
                LOGGER.error(
                    "Serial port was closed. Re-opening and flushing buffers. Est. dur.: 1s."
                )
                self.port.open()
                # force buffer clear
                self.port.write(bytes(self.LF, self.encoding))
                self.port.write(bytes(self.LF, self.encoding))
                self.port.read_all()
                sleep(0.5)
                self.port.reset_input_buffer()
                self.port.reset_output_buffer()
                sleep(0.5)
                # raise serial.SerialTimeoutException('Write timeout')  # for test purposes

            assert isinstance(cmd_str, str) or isinstance(cmd_str, list)
            if isinstance(cmd_str, str):
                return __execute_single_str(cmd_str)
            if isinstance(cmd_str, list):
                for _ in cmd_str:
                    isinstance(_, str)
                return __execute_list_of_str(cmd_str)
            raise AssertionError("Expected str or List[str]")

        except serial.SerialTimeoutException as ser_timeout:
            LOGGER.critical("Serial Timeout. Consider re-connecting serial device.")
            LOGGER.exception(ser_timeout)
            self.port.close()
        except serial.SerialException as ser_except:
            LOGGER.critical(
                "Serial Error. This should not happen. Please research reason."
            )
            LOGGER.exception(ser_except)
            self.port.close()
        except Exception as _e:
            LOGGER.critical("Unexpected exception.")
            LOGGER.exception(_e)
            raise _e

    def close_port(self) -> None:
        if self.port.is_open:
            self.port.close()


def hw_response_simulator(hw: HWInterface, cmd_str: GenericCommand) -> None:
    try:
        # sleep(0.1 * random.randint(1, 10))  # simulate delay
        if LOGGER_INFO_ENABLED:
            LOGGER.info(
                """
    finished processing %s.
    now waiting for 200/115200 seconds to simulate receival of 200 symbols with 115200 Baude""",
                cmd_str.uuid,
            )
        sleep(200 / 115200)
        if cmd_str.timed_out.is_set():
            return  # cmd_str
        _: str = cmd_str.get_executable_string()
        cmd_str.set_cmd_result(
            "".join(random.sample(str(_), len(str(_))))
        )  # random string response
        return  # cmd_str
    except KeyboardInterrupt as _k:
        raise _k
    except Exception as e:
        raise e


def execute_command(
    hw: HWInterface, cmd: Union[GenericCommand, List[GenericCommand]], retries: int = 2
) -> None:
    """
    reference wrapper function implementation
    for sending commands to the serial device
    and storing the received answers
    """

    def __execute_single_command(
        _hw: HWInterface, _cmd: GenericCommand, _retries: int
    ) -> bool:
        for retry_num in range(_retries):
            try:
                result: Optional[Union[str, List[Optional[str]]]] = _hw.execute(
                    _cmd.get_executable_string()
                )
                _cmd.set_cmd_as_executed()
                if result and isinstance(result, str):
                    _cmd.set_cmd_result(result)
                    return True
                return False
            except KeyboardInterrupt as _k:
                if LOGGER_INFO_ENABLED:
                    LOGGER.info("Encountered KeyboardInterrupt.")
                raise _k
            except Exception as e:
                LOGGER.exception("Encountered unexpected Exception.")
                if retry_num < retries - 1:
                    continue
                raise e
        return False

    def __execute_multiple_command(
        _hw: HWInterface, _cmds: List[GenericCommand], _retries: int
    ) -> None:
        for cmd in _cmds:
            success: bool = __execute_single_command(_hw, cmd, _retries)
            if not success:
                break

    if isinstance(cmd, GenericCommand):
        __execute_single_command(hw, cmd, retries)
    elif isinstance(cmd, list):
        for _ in cmd:
            assert isinstance(_, GenericCommand)
        __execute_multiple_command(hw, cmd, retries)
    else:
        raise AssertionError(f"Input is not of type GenericCommand. It is {type(cmd)}")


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


class LedControl:
    """
    TODO: keep updated and add new commands. Document too
    """

    def __init__(self, cmd_executor: CmdExecutor):
        self.executor: CmdExecutor = cmd_executor

    def __execute_cmd(
        self, cmd: Union[GenericCommand, List[GenericCommand]]
    ) -> Union[GenericCommand, List[GenericCommand]]:
        def __single(_cmd: GenericCommand):
            _cmd.is_valid()

        def __multiple(_cmd: Union[GenericCommand, List[GenericCommand]]):
            if isinstance(_cmd, GenericCommand):
                __single(_cmd)
            elif isinstance(_cmd, list):
                for _c in _cmd:
                    __multiple(_c)
            else:
                raise TypeError(
                    "Only GenericCommands and List[GenericCommand] are supported."
                )

        try:
            __multiple(cmd)
        except (AssertionError, AttributeError) as e:
            LOGGER.exception("LedConfig command not configured correctly")
            LOGGER.critical(e)
            raise e
        except Exception as e:
            LOGGER.exception("Encountered unexpected exception.")
            raise e
        else:
            _t: threading.Thread = create_command_execution_thread(
                processor=self.executor, cmd=cmd
            )
            _t.start()
            _t.join()
            return cmd  # if cmd.get_cmd_result_as_str() else None

    def __execute_privileged_cmd(self, cmd: GenericCommand) -> Optional[GenericCommand]:
        try:
            assert self.game_mode(enter_gamemode=True) is not None
        except AssertionError:
            LOGGER.critical("Unable to get elevated privileges.")
            return None
        return_val: Union[GenericCommand, List[GenericCommand]] = self.__execute_cmd(
            cmd
        )
        assert isinstance(return_val, GenericCommand)
        try:
            assert self.game_mode(enter_gamemode=False) is not None
        except AssertionError:
            LOGGER.critical("Unable to release elevated privileges.")
        return return_val

    def __execute_single_cmd(
        self, cmd: GenericCommand, privileged: bool = False
    ) -> Optional[GenericCommand]:
        return_val: Optional[Union[GenericCommand, List[GenericCommand]]]
        if privileged:
            return_val = self.__execute_privileged_cmd(cmd)
        else:
            return_val = self.__execute_cmd(cmd)
        assert return_val and isinstance(return_val, GenericCommand)
        return return_val

    def execute_pre_constructed_cmd(
        self, cmds: Union[GenericCommand, List[GenericCommand]]
    ) -> Union[GenericCommand, List[GenericCommand]]:
        return self.__execute_cmd(cmds)

    def led_version(self, bus: int, addr: str) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_version(bus=bus, addr=addr)
        return self.__execute_single_cmd(cmd)

    def led_config(self, bus: int, addr: str) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_config(bus=bus, addr=addr)
        return self.__execute_single_cmd(cmd)

    def led_pwm(self, channel: int, duty: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_pwm(channel=channel, duty=duty)
        return self.__execute_single_cmd(cmd)

    def led_current(
        self,
        bus: int,
        addr: str,
        ch: str,
        current: int,
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_current(
            bus=bus, addr=addr, ch=ch, current=current
        )
        return self.__execute_single_cmd(cmd)

    def led_driver_pwm(
        self, bus: int, addr: str, ch: str, value: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_driver_pwm(
            bus=bus, addr=addr, ch=ch, value=value
        )
        return self.__execute_single_cmd(cmd, privileged=True)

    def led_driver_dac(
        self, bus: int, addr: str, ch: str, value: Any
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_driver_dac(
            bus=bus, addr=addr, ch=ch, value=value
        )
        # TODO: find out which type value is
        return self.__execute_single_cmd(cmd, privileged=True)

    def led_enable(self, board: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_enable(board=board)
        return self.__execute_single_cmd(cmd, privileged=True)

    def led_disable(self, board: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_disable(board=board)
        return self.__execute_single_cmd(cmd, privileged=True)

    def info(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.info()
        return self.__execute_single_cmd(cmd)

    def restart(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.restart()
        return self.__execute_single_cmd(cmd)

    def stop(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.stop()
        return self.__execute_single_cmd(cmd)

    def status_led(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.status_led()
        return self.__execute_single_cmd(cmd)

    def game_mode_status(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.game_mode_status()
        return self.__execute_single_cmd(cmd)

    def game_mode(self, enter_gamemode: bool) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.game_mode(
            enter_gamemode=enter_gamemode
        )
        return self.__execute_single_cmd(cmd)

    def power_status(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.power_status()
        return self.__execute_single_cmd(cmd)
