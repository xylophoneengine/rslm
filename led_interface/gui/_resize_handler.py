from typing import Callable, Dict

import flet as flt

__RESIZE_HANDLERS: Dict[str, Callable] = {}


def add_resize_handler(event_id: str, handler: Callable) -> None:
    global __RESIZE_HANDLERS
    __RESIZE_HANDLERS[event_id] = handler


def remove_resize_handler(event_id: str) -> None:
    global __RESIZE_HANDLERS
    del __RESIZE_HANDLERS[event_id]


def global_resize_handler(e: flt.ControlEvent) -> None:
    global __RESIZE_HANDLERS
    for _, handler in __RESIZE_HANDLERS.items():
        handler(e)
