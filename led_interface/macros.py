import typing as _tp

import led_interface.led_command_lib._serialization as _ser
import led_interface.led_command_lib.led as _led
from led_interface.led_command_lib._generic_command import GenericCommand
from led_interface.led_command_lib._generic_command import (
    GenericCommand as _GenericCommand,
)


class __Macro(_ser.ConsecutiveCommands):
    def __init__(self) -> _tp.Sequence[GenericCommand]:
        super().__init__()


class SetAllLedPWM(__Macro):
    def __init__(self, duty: int) -> _tp.Sequence[_GenericCommand]:
        super().__init__()
        self.description = "Sets the duty cycle for all channels to the given value."
        self.short_name = "Set PWM duty cycle"

        self.duty: int = duty
        if duty:
            self.construct()

    def construct(self) -> None:
        cmd: _led.LedPwm = _led.LedPwm()

        bounds: _tp.List[int] = cmd.get_attr_specs("channel")["valid_values"]

        for i in range(min(bounds), max(bounds)):
            _cmd: _led.LedPwm = cmd.__class__()
            _cmd.channel = i
            _cmd.duty = self.duty
            _cmd.delay_seconds = 0
            self.append(_cmd)
