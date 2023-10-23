import importlib
import logging
import xml.etree.ElementTree as ET
from typing import Any, List, Union

from led_interface.led_command_lib._generic_command import GenericCommand

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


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
