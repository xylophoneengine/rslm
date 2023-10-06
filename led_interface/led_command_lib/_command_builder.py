from typing import Any
import logging
from led_interface.led_command_lib import common as _common
from led_interface.led_command_lib import led as _led
from led_interface.led_command_lib import power as _power
from led_interface.led_command_lib import tec as _tec
from led_interface.led_command_lib._generic_command import GenericCommand

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


class GenericCommandBuilder:
    @staticmethod
    def __assert_config_status() -> None:
        if not GenericCommand.hardware_config:
            """parse config toml and set dict"""
            raise AttributeError(
                "No config was loaded. Please configure the GenericCommand first."
            )

    @staticmethod
    def info() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _common.Info()

    @staticmethod
    def restart() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _common.Restart()

    @staticmethod
    def stop() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _common.Stop()

    @staticmethod
    def status_led() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _common.StatusLed()

    @staticmethod
    def game_mode_status() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _common.GameModeStatus()

    @staticmethod
    def game_mode(enter_gamemode: bool) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _common.GameMode()
        cmd.enter_gamemode = enter_gamemode
        return cmd

    @staticmethod
    def memory() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _common.Memory()
        return cmd

    @staticmethod
    def led_version(bus: int, addr: str) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedVersion()
        cmd.bus = bus
        cmd.addr = addr
        return cmd

    @staticmethod
    def led_config(bus: int, addr: str) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedConfig()
        cmd.bus = bus
        cmd.addr = addr
        return cmd

    @staticmethod
    def led_pwm(channel: int, duty: int) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedPwm()
        cmd.channel = channel
        cmd.duty = duty
        return cmd

    @staticmethod
    def led_freq(channel: int, freq: int) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedFreq()
        cmd.channel = channel
        cmd.freq = freq
        return cmd

    @staticmethod
    def led_current(
        bus: int,
        addr: str,
        ch: str,
        current: int,
    ) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedCurrent()
        cmd.bus = bus
        cmd.addr = addr
        cmd.ch = ch
        cmd.current = current
        return cmd

    @staticmethod
    def led_driver_pwm(bus: int, addr: str, ch: str, value: int) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedDriverPwm()
        cmd.bus = bus
        cmd.addr = addr
        cmd.ch = ch
        cmd.value = value
        return cmd

    @staticmethod
    def led_driver_dac(bus: int, addr: str, ch: str, value: Any) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedDriverDac()
        cmd.bus = bus
        cmd.addr = addr
        cmd.ch = ch
        cmd.value = value
        # TODO: find out which type value is
        return cmd

    @staticmethod
    def led_enable(board: int) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedEnable()
        cmd.board = board
        return cmd

    @staticmethod
    def led_disable(board: int) -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedDisable()
        cmd.board = board
        return cmd

    @staticmethod
    def led_rescan() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedRescan()
        return cmd

    @staticmethod
    def led_status() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        cmd: GenericCommand = _led.LedStatus()
        return cmd

    @staticmethod
    def power_status() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _power.PowerStatus()

    # TODO implement Tec commmands
    @staticmethod
    def tec_status() -> GenericCommand:
        GenericCommandBuilder.__assert_config_status()
        return _tec.TecStatus()
