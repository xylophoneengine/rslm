import logging
import random
from abc import ABC, abstractmethod
from time import sleep
from typing import Any, Dict, List, Optional, Union

import serial

from led_interface.led_command_lib import GenericCommand

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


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
        Expected Message: %s
        Received Message: '%s'""",
                    cmd,
                    cmd,
                    cmd_echo,
                )
                self.close_port()  # close port to initiate pipe flush as smth must have went wrong
                return None
                # return None
            # assert (
            #     cmd == cmd_echo
            # ), "Sent message and message confirmation are not identical."
            self.port.write(bytes(self.LF, self.encoding))  # execute command
            self.port.read(self.LF_len)
            answer: str = self.port.read_until(
                bytes(self.msg_terminator, self.encoding)
            ).decode(self.encoding)
            return answer

        def __execute_list_of_str(cmds: List[str]) -> List[Optional[str]]:
            _return: List[Optional[str]] = []
            for _cmd in cmds:
                _return.append(__execute_single_str(_cmd))
            # return list(map(__execute_single_str, cmds))
            return _return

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
