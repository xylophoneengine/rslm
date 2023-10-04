from typing import Any, List, Optional, Dict, Union
from abc import ABCMeta, abstractmethod
import uuid
import threading
import tomllib_python311 as tomllib
import logging
from os.path import abspath
import types
import importlib
import xml.etree.ElementTree as ET


logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


API_CONFIG_SECTION_ID: str = "API"
API_CONFIG_VALID_VALUES_SECTION_ID: str = "valid_values"
API_CONFIG_PARAM_TYPE_ID: str = "type"
API_CONFIG_CUSTOM_COMMANDS_SECTION_ID: str = "custom_commands"

API_CONFIG_PARAM_TYPE_STRING_ID: str = "string"
API_CONFIG_PARAM_TYPE_INT_ID: str = "integer"
API_CONFIG_PARAM_TYPE_FLOAT_ID: str = "float"
API_CONFIG_PARAM_TYPE_BOOL_ID: str = "bool"


def _make_getter(attr):
    def getter(self):
        return self.generic_getter(self, attr)

    return getter


def _make_setter(attr):
    def setter(self, value: Any):
        return self.generic_setter(attr=attr, value=value)

    return setter


class __GenericCommandMetaClass(ABCMeta):
    """
    Metaclass to execute commands after construction is done.
    It is used for __setattr__ override to include parameter checking on attribute assignment
    via "=", setattr() or __setattr__()
    """

    def __call__(cls, *args, **kwargs):
        obj = super().__call__(*args, **kwargs)
        obj._python_obj_initialized = True  # set object as initialized
        return obj


class GenericCommand(metaclass=__GenericCommandMetaClass):  # type: ignore
    hardware_config_file: Optional[str] = None
    hardware_config: Optional[Dict[str, Dict[str, Any]]] = None
    """Generic base class for all Commands"""

    @abstractmethod
    def __init__(
        self,
        base_command: str,
        ordered_param_name_list: List[str] = [],
        needs_gamemode: bool = False,
    ):
        # if self.__class__ is GenericCommand:
        #     LOGGER.critical("GenericCommand is an abstract class. Please subtype.")
        #     raise RuntimeError("GenericCommand is abstract.")
        if not self.hardware_config:
            """parse config toml and set dict"""
            raise AttributeError("No config was loaded")

        self._python_obj_initialized: bool = False

        self.sorted_param_list: List[str] = ordered_param_name_list
        """list of parameters this command has"""

        self.base_command: str = base_command
        """the command without parameters"""

        self._hw_return_val: Optional[str] = None
        """the return value from hardware as a string"""

        self._hw_return_val_dict: Optional[Dict[str, Any]] = None
        """the return value from hardware as a dict"""

        self.needs_gamemode: bool = needs_gamemode
        """boolean flag indicating if this command needs elevated priviliges"""

        self.lock: threading.Condition = threading.Condition()
        """lock to prevent concurrent modifications"""

        for attr in self.sorted_param_list:
            # add getter and setters
            _: str = attr.replace(" ", "_")
            # use MethodType to cast dynamic method to instance method
            self.__dict__[f"get_{_}"] = types.MethodType(_make_getter(attr), self)
            self.__dict__[f"set_{_}"] = types.MethodType(_make_setter(attr), self)

        self.uuid: uuid.UUID = uuid.uuid4()
        """uuid for command identification"""

        self.timed_out: threading.Event = threading.Event()
        """timeout flag. if set a timeout occured during execution"""

        self.config_section_name: Optional[str] = None
        """
            section name where command specifications are stored in the config toml-file
            value is to be set by sub classes
        """

        self.executed: threading.Event = threading.Event()
        """stores if cmd was executed. to be set by executor"""

        self.execution_successful_flag: threading.Event = threading.Event()
        """stores if execution was successful"""

        self.delay_seconds: float = 0
        """
            field where user can store how many seconds is to be waited after executing this
            command in a series of commands. The idea is that the user can create a list of commands
            and that a command executor takes that list, executes a command and then waits for X
            seconds before executing the next command.
        """

    def set_cmd_as_executed(self):
        if not self.executed.isSet():
            self.executed.set()

    def was_executed(self) -> bool:
        return self.executed.isSet()

    def execution_successful(self) -> bool:
        return self.execution_successful_flag.isSet()

    def generic_getter(self, attr: str):
        """access value of passed attribute
        Args:
            attr (str): name of the attribute
        Returns:
            Any: value of the attribute
        """
        return self.__getattribute__(attr)

    def generic_setter(self, attr: str, value: Any):
        """set value of the passed attribute
        Args:
            attr (str): name of the attribute to be set
            val (Any): the new value of the attribute
        """
        return self.__setattr__(attr, value)

    def set_cmd_result(self, msg: str):
        """the execution result of this command is stored with this method.
        Result is parsed for needed data and stored in a dict.

        take a look at:
            * GenericCommand.__hw_return_val
            * GenericCommand.__hw_return_val_dict
            * GenericCommand.__parse_cmd_result()

        inheriting classes should implement result validity checking by overriding this or the
        GenericCommand.__parse_cmd_result() method.

        An AssertionError is propagated to the caller of this method if result is not valid.

        Args:
            msg (str): execution result as string
        """
        self._parse_cmd_result(msg=msg)
        self.set_cmd_as_executed()
        if LOGGER_DEBUG_ENABLED:
            LOGGER.debug(
                """
    Command execution successful.
    ID: %s
    Command: '%s'
    Result: '%s'""",
                self.uuid,
                str(self),
                self.get_cmd_result_as_str(),
            )

    @abstractmethod
    def _parse_cmd_result(self, msg: str) -> None:
        """Result parsing and structured storage into a dict.
        This method needs to be overriden by each command.

        inheriting classes should implement result validity checking by overriding this or the
        GenericCommand._parse_cmd_result() method.
        self.execution_successful_flag.set() is to be called to indicate successful execution.

        An AssertionError is propagated to the caller of this method if result is not valid.
        """
        self._hw_return_val = msg
        self._hw_return_val_dict = {"msg": msg}
        self.execution_successful_flag.set()

    def get_cmd_result_as_dict(self) -> Optional[Dict[str, Any]]:
        """the execution result of this command is accessed with this method

        Returns:
            Dict[str, Any] or None: execution result as string if applicable
        """
        return self._hw_return_val_dict

    def get_cmd_result_as_str(self) -> Optional[str]:
        """the execution result of this command is accessed with this method
        Returns:
            str or None: execution result as string if applicable
        """
        return self._hw_return_val

    # def cmd_result_is_none(self) -> bool:
    #     """returns true if cmd result is None"""
    #     return self.__hw_return_val is None

    def __str__(self):
        """creates string representation of this command"""
        return self.to_str()

    def to_str(self):
        """creates string representation of this command"""
        __cmd_as_str: str = self.base_command
        for param in self.sorted_param_list:
            __cmd_as_str += " " + str(self.generic_getter(param))
        return __cmd_as_str

    def get_executable_string(self) -> str:
        """
        returns the stringh which can be executed.
        Raises Union[AssertionError, AttributeError] if command is invalid
        """
        if self.config_section_name is None:
            LOGGER.critical("Command type was not set. Unable to check config.")
            raise AttributeError("Command type not set.")
        cfg: Dict[str, Any] = self.__get_config()
        for param in self.sorted_param_list:
            assert (
                self.generic_getter(param) is not None
            ), f"mandatory parameter '{param}' is None."
            assert (
                self.__check_if_param_conforms_spec(
                    param_name=param,
                    param_value=self.generic_getter(attr=param),
                    specifications_dict=cfg[param],
                )
                is True
            ), f"Parameter '{param}' does not conform specification. View logs for more details"
        return self.to_str()

    def is_valid(self) -> None:
        """raises AssertionError if command is invalid"""
        self.get_executable_string()

    def __hash__(self):
        return hash(self.uuid)

    def __eq__(self, obj: Any):
        if not isinstance(obj, type(self)):
            return False
        return self.uuid == obj.uuid

    def __get_config(self) -> Dict[str, Any]:
        """returns the needed section of the hardware config"""
        assert (
            self.config_section_name and GenericCommand.hardware_config
        ), "GenericCommand not properly configured."
        cfg: Dict[str, Any] = GenericCommand.hardware_config[API_CONFIG_SECTION_ID][
            self.config_section_name
        ]
        if self.base_command in cfg[API_CONFIG_CUSTOM_COMMANDS_SECTION_ID]:
            return cfg[self.base_command]
        return cfg

    @classmethod
    def read_config(cls, config_path: str) -> None:
        """static method to parse config file"""
        if LOGGER_INFO_ENABLED:
            LOGGER.info("Using config following file: %s", config_path)
        GenericCommand.hardware_config_file = config_path
        GenericCommand.hardware_config = tomllib.load(open(config_path, "rb"))  # type: ignore
        if LOGGER_DEBUG_ENABLED:
            LOGGER.debug(
                "Config %s loaded.\nContents:\n%s",
                abspath(config_path),
                str(GenericCommand.hardware_config),
            )

    def __check_if_param_conforms_spec(
        self, param_name: str, param_value: Any, specifications_dict: Dict[str, Any]
    ) -> bool:
        """checks if param conforms to the given specification"""

        def __string_conforms_spec() -> bool:
            """checks if param conforms to the given specification"""
            valid_vals: List[Any] = specifications_dict[
                API_CONFIG_VALID_VALUES_SECTION_ID
            ]
            if param_value not in valid_vals:
                LOGGER.critical(
                    """
    Value of parameter '%s' does not conform specification.
    Command ID: %s
    Command: '%s'
    Parameter: '%s'
    Parameter Value: '%s'
    Valid Values: %s""",
                    param_name,
                    self.uuid,
                    str(self),
                    param_name,
                    param_value,
                    valid_vals,
                )
                return False
            return True

        def __number_conforms_spec() -> bool:
            """checks if param conforms to the given specification"""
            valid_vals: List[Any] = specifications_dict[
                API_CONFIG_VALID_VALUES_SECTION_ID
            ]
            if len(valid_vals) < 2:
                LOGGER.critical(
                    """
    Bounds for parameter '%s' are incomplete ('%s').
    Config seems to be incomplete.""",
                    param_name,
                    valid_vals,
                )
                raise AttributeError("Config malformed. Check logs for more detail")
            if len(valid_vals) > 2:
                LOGGER.critical(
                    """
    Bounds for parameter '%s' are malformed ('%s').
    Expected two values. %s were passed.
    Config seems to be incomplete.""",
                    param_name,
                    valid_vals,
                    str(len(valid_vals)),
                )
                raise NotImplementedError(
                    "Config malformed. Check logs for more detail"
                )

            _min: int = min(valid_vals)
            _max: int = max(valid_vals)

            if _min <= param_value and _max >= param_value:
                return True

            LOGGER.critical(
                """
    Value of parameter '%s' does not conform specification.
    Command ID: %s
    Command: '%s'
    Parameter: '%s'
    Parameter Value: '%s'
    Lower Bound: %s
    Upper Bound: %s""",
                param_name,
                self.uuid,
                str(self),
                param_name,
                param_value,
                str(_min),
                str(_max),
            )
            return False

        specified_param_type: str = specifications_dict[API_CONFIG_PARAM_TYPE_ID]

        if specified_param_type == API_CONFIG_PARAM_TYPE_STRING_ID:
            if not isinstance(param_value, str):
                raise AttributeError(
                    f"Parameter '{param_name}'='{param_value}' ({type(param_value)}) is not a string."
                )
            if API_CONFIG_VALID_VALUES_SECTION_ID not in specifications_dict:
                # config has no restrictions on possible values
                return True
            return __string_conforms_spec()

        elif specified_param_type == API_CONFIG_PARAM_TYPE_INT_ID:
            if not isinstance(param_value, int):
                raise AttributeError(
                    f"Parameter '{param_name}'='{param_value}' ({type(param_value)}) is not an int."
                )
            if API_CONFIG_VALID_VALUES_SECTION_ID not in specifications_dict:
                # config has no restrictions on possible values
                return True
            return __number_conforms_spec()

        elif specified_param_type == API_CONFIG_PARAM_TYPE_FLOAT_ID:
            if not isinstance(param_value, float):
                raise AttributeError(
                    f"Parameter '{param_name}'='{param_value}' ({type(param_value)}) is not a float."
                )
            if API_CONFIG_VALID_VALUES_SECTION_ID not in specifications_dict:
                # config has no restrictions on possible values
                return True
            return __number_conforms_spec()

        elif specified_param_type == API_CONFIG_PARAM_TYPE_BOOL_ID:
            if not isinstance(param_value, bool):
                raise AttributeError(
                    f"Parameter '{param_name}'='{param_value}' ({type(param_value)}) is not a boolean."
                )
            return True

        else:
            LOGGER.critical(
                """
    Unexpected parameter type encountered in config.
    Parameter '%s' is specified as '%s'.
    Supported types are:
        %s""",
                param_name,
                specified_param_type,
                [
                    API_CONFIG_PARAM_TYPE_STRING_ID,
                    API_CONFIG_PARAM_TYPE_INT_ID,
                    API_CONFIG_PARAM_TYPE_FLOAT_ID,
                    API_CONFIG_PARAM_TYPE_BOOL_ID,
                ],
            )
            raise NotImplementedError(
                f"Specified parameter type '{param_name}' of '{specified_param_type}' is not supported."
            )

    def serialize(self) -> ET.Element:
        serialized_cmd: ET.Element = ET.Element("LedCommand")
        serialized_cmd.set("module", self.__module__)
        serialized_cmd.set("type", self.__class__.__name__)
        serialized_cmd.set("delayInSeconds", str(self.delay_seconds))
        for param in self.sorted_param_list:
            serialized_param: ET.Element = ET.SubElement(serialized_cmd, param)
            value: Any = self.__getattribute__(param)
            serialized_param.text = str(value)
            serialized_param.set("type", self.__get_config()[param]["type"])
        return serialized_cmd

    def __setattr__(self, attr: str, value: Any):
        if (
            not hasattr(self, "_python_obj_initialized")
            or not self._python_obj_initialized
        ):
            super().__setattr__(attr, value)
            return
        if attr in self.sorted_param_list:
            cfg: Dict[str, Any] = self.__get_config()
            assert self.__check_if_param_conforms_spec(attr, value, cfg[attr])
        super().__setattr__(attr, value)


# import sub modules only after GnericCommand defintion to prevent circular import
try:
    from . import common as _common
    from . import led as _led
    from . import power as _power
    from . import tec as _tec

    # import tec as _tec  # TODO implement Tec commmands
except ImportError as e:
    raise e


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


def serialize_generic_command_program(
    cmds: Union[GenericCommand, List[Union[GenericCommand, List[GenericCommand]]]]
) -> ET.ElementTree:
    def __serialize(_cmds) -> ET.Element:
        if isinstance(_cmds, GenericCommand):
            _cmds.is_valid()
            return _cmds.serialize()
        assert isinstance(_cmds, list)

        list_root: ET.Element = ET.Element("ConsecutiveCommands")
        for element in _cmds:
            if isinstance(element, GenericCommand):
                element.delay_seconds = 0
                list_root.append(element.serialize())
            elif isinstance(element, list):
                list_root.append(__serialize(element))
            else:
                raise AssertionError(
                    f"Element not GenericCommand or List[GenericCommand], but'{type(element)}'."
                )
        return list_root

    root_element = ET.Element("LedCommandPlaylist")
    if isinstance(cmds, GenericCommand):
        root_element.append(__serialize(cmds))
        return ET.ElementTree(root_element)
    elif isinstance(cmds, list):
        for cmd in cmds:
            root_element.append(__serialize(cmd))
        return ET.ElementTree(root_element)

    raise AssertionError(
        f"Element not GenericCommand or List[GenericCommand], but'{type(cmds)}'."
    )


def deserialize_generic_command_program(
    xml_root: Union[ET.ElementTree, str]
) -> Union[GenericCommand, List[GenericCommand]]:
    """
    this methods takes xml serialized GenericCommands as input and returns a recursive list of
    GenericCommands.
    All recursively contained lists of GenericCommands are sets of Commands which are to
    be directly executed on after the other in the order of the list.
    """

    def __deserialize(_xml_element) -> Union[GenericCommand, List[GenericCommand]]:
        program: List[Any] = []
        if _xml_element.tag == "LedCommandPlaylist":
            for child in _xml_element:
                program.append(__deserialize(child))
        elif _xml_element.tag == "ConsecutiveCommands":
            for child in _xml_element:
                program.append(__deserialize(child))
        elif _xml_element.tag == "LedCommand":
            module_name: str = _xml_element.get("module")
            class_name: str = _xml_element.get("type")
            delay_seconds: float = float(_xml_element.get("delayInSeconds"))
            cmd: GenericCommand = getattr(
                importlib.import_module(module_name), class_name
            )()
            cmd.delay_seconds = delay_seconds
            for param in _xml_element:
                param_name: str = param.tag
                param_type: str = param.get("type")
                if not param.text or param.text == "None":
                    LOGGER.critical(
                        "Parameter '%s' was serialized without a value.", param.tag
                    )
                if param_type == "string":
                    cmd.__setattr__(param_name, str(param.text))
                elif param_type == "int":
                    cmd.__setattr__(param_name, int(param.text))
                elif param_type == "float":
                    cmd.__setattr__(param_name, int(param.text))
                elif param_type == "bool":
                    cmd.__setattr__(param_name, bool(param.text))
                else:
                    raise AssertionError(
                        f"Unknown parameter type '{param_type}'. Expected str, bool, int, or float."
                    )
            return cmd
        else:
            raise AssertionError("Unknown XML-tag '{_xml_element.tag}'.")
        return program

    if isinstance(xml_root, ET.ElementTree):
        return __deserialize(xml_root.getroot())
    elif isinstance(xml_root, ET.Element):
        return __deserialize(xml_root)
    return __deserialize(ET.parse(xml_root).getroot())
