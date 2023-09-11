import logging
import threading
from queue import Queue, Empty
from time import sleep
from typing import Any, Dict, List, Optional, Callable, Union

from led_command_lib import GenericCommand, GenericCommandBuilder
import serial
import tomllib_python311


logging.getLogger(__name__).addHandler(logging.NullHandler())

# this constant is the section name in which the hardware configuration is stored
# take a look at the default toml file for more information
HARDWARE_CONFIG_SECTION: str = "HARDWARE_INFO"


class HWInterface:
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
        self.port.close()

    def execute(
        self,
        cmd_str: Union[str, List[str]],
    ) -> Optional[Union[str, List[str]]]:
        """
            writes the passed string to the serial port and returns the received message as a string
            throws Exceptions if something goes wrong.
            Error handling needs to be performed by the caller.
        """
        def __execute_single_str(cmd: str) -> Optional[str]:
            chunked_cmd: List[bytes] = [
                bytes(cmd[_i: _i + 8], self.encoding)
                for _i in range(
                    0,
                    len(cmd),
                    self.max_serial_buffer_size
                )
            ]
            cmd_echo: str = ""
            for chunk in chunked_cmd:
                _actual_l: int = len(chunk)
                _l: int = self.port.write(chunk)
                assert _l is not None, "Expected number of written bytes. Received None."
                assert _l == len(chunk), f"Message was {_actual_l} bytes long, but {_l} were written."
                cmd_echo += self.port.read(_actual_l).decode(self.encoding)
            if cmd != cmd_echo:
                logging.critical(
                    """
        Unknown error. Sent message and message confirmation are not identical.
        Sent Message: %s
        Received Message: '%s'""",
                    cmd,
                    cmd_echo
                )
            assert cmd == cmd_echo, "Sent message and message confirmation are not identical."
            self.port.write(bytes(self.LF, self.encoding))  # execute command
            self.port.read(self.LF_len)
            answer: str = self.port.read_until(
                bytes(self.msg_terminator, self.encoding)
            ).decode(self.encoding)
            return answer

        def __execute_list_of_str(cmds: List[str]) -> Optional[List[str]]:
            return list(map(__execute_single_str, cmds))

        try:
            if not self.port.is_open:
                self.port.open()

            # force buffer clear
            self.port.write(bytes(self.LF, self.encoding))
            self.port.write(bytes(self.LF, self.encoding))
            self.port.read_all()
            sleep(0.5)
            self.port.reset_input_buffer()
            self.port.reset_output_buffer()

            assert isinstance(cmd_str, str) or isinstance(cmd_str, list)
            if isinstance(cmd_str, str):
                return __execute_single_str(cmd_str)
            if isinstance(cmd_str, list):
                for _ in cmd_str:
                    isinstance(_, str)
                return __execute_list_of_str(cmd_str)
            raise AssertionError("Expected str or List[str]")

        except serial.SerialTimeoutException as ser_timeout:
            logging.error(
                "Serial Timeout."
            )
            logging.exception(
                ser_timeout
            )
            self.port.close()
        except serial.SerialException as ser_except:
            logging.critical("Serial Error.")
            logging.exception(
                ser_except
            )
            self.port.close()
        except Exception as _e:
            logging.critical("Unexpected exception.")
            logging.exception(_e)
            raise _e

    def close_port(self) -> None:
        if self.port.is_open:
            self.port.close()


def execute_command(
    hw: HWInterface,
    cmd: Union[GenericCommand, List[GenericCommand]],
    retries: int = 2
) -> None:
    """
        reference wrapper function implementation
        for sending commands to the serial device
        and storing the received answers
    """
    def __execute_single_command(_hw: HWInterface, _cmd: GenericCommand, _retries: int) -> bool:
        for retry_num in range(_retries):
            try:
                result: Optional[str] = _hw.execute(_cmd.get_executable_string())
                if result:
                    _cmd.set_cmd_result(result)
                    return True
                return False
            except KeyboardInterrupt as _k:
                logging.info("Encountered KeyboardInterrupt.")
                raise _k
            except Exception as e:
                logging.exception("Encountered unexpected Exception.")
                if retry_num < retries - 1:
                    continue
                raise e
        return False

    def __execute_multiple_command(
        _hw: HWInterface,
        _cmds: List[GenericCommand],
        _retries: int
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
        hw_interface: Optional[HWInterface] = None,
        hw_response_callable: Callable = execute_command,
        daemon_mode: bool = False,
        config_file: str = "./hw_config.toml"
    ):
        GenericCommand.read_config(config_path=config_file)
        self.hw: HWInterface = hw_interface if hw_interface else HWInterface(
            tomllib_python311.load(open(config_file, "rb"))[HARDWARE_CONFIG_SECTION]
        )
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
        self.hw.close_port()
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
                cmd.get_cmd_result_as_str()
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
            return cmd if cmd.get_cmd_result_as_str() else None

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
        cmd: GenericCommand = GenericCommandBuilder.led_version()
        return self.__execute_cmd(cmd)

    def led_config(
        self,
        bus: int,
        addr: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_config(bus=bus, addr=addr)
        return self.__execute_cmd(cmd)

    def led_pwm(
        self,
        channel: int,
        duty: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_pwm(channel=channel, duty=duty)
        return self.__execute_cmd(cmd)

    def led_current(
        self,
        bus: int,
        addr: str,
        ch: str,
        current: int,
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_current(
            bus=bus,
            addr=addr,
            ch=ch,
            current=current
        )
        return self.__execute_cmd(cmd)

    def led_driver_pwm(
        self,
        bus: int,
        addr: str,
        ch: str,
        value: int
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_driver_pwm(
            bus=bus,
            addr=addr,
            ch=ch,
            value=value
        )
        return self.__execute_privileged_cmd(cmd)

    def led_driver_dac(
        self,
        bus: int,
        addr: str,
        ch: str,
        value: Any
    ) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_driver_dac(
            bus=bus,
            addr=addr,
            ch=ch,
            value=value
        )
        # TODO: find out which type value is
        return self.__execute_privileged_cmd(cmd)

    def led_enable(self, board: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_enable(board=board)
        return self.__execute_privileged_cmd(cmd)

    def led_disable(self, board: int) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.led_disable(board=board)
        return self.__execute_privileged_cmd(cmd)

    def info(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.info()
        return self.__execute_cmd(cmd)

    def restart(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.restart()
        return self.__execute_cmd(cmd)

    def stop(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.stop()
        return self.__execute_cmd(cmd)

    def status_led(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.status_led()
        return self.__execute_cmd(cmd)

    def game_mode_status(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.game_mode_status()
        return self.__execute_cmd(cmd)

    def game_mode(self, enter_gamemode: bool) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.game_mode(enter_gamemode=enter_gamemode)
        return self.__execute_cmd(cmd)

    def power_status(self) -> Optional[GenericCommand]:
        cmd: GenericCommand = GenericCommandBuilder.power_status()
        return self.__execute_cmd(cmd)
