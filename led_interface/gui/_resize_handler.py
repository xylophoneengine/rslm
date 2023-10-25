import uuid
from inspect import iscoroutinefunction
from typing import Callable, Dict, Union

import flet as flt

__RESIZE_HANDLERS: Dict[Union[str, uuid.UUID], Callable] = {}


def add_resize_handler(event_id: Union[str, uuid.UUID], handler: Callable) -> None:
    global __RESIZE_HANDLERS
    if iscoroutinefunction(handler):
        __RESIZE_HANDLERS[event_id] = handler
    else:
        raise ValueError()


def remove_resize_handler(event_id: Union[str, uuid.UUID]) -> None:
    global __RESIZE_HANDLERS

    if event_id in __RESIZE_HANDLERS:
        del __RESIZE_HANDLERS[event_id]
    return


async def global_resize_handler(e: flt.ControlEvent) -> None:
    global __RESIZE_HANDLERS
    for _, handler in __RESIZE_HANDLERS.items():
        await handler(e)

    await e.page.update_async()
