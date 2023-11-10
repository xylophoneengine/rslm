from typing import Union

import flet as flt


async def exit_view(e: Union[flt.ViewPopEvent, flt.ControlEvent]) -> None:
    _page: flt.Page = e.page
    popped: flt.View = _page.views.pop()
    if popped.route == "/":
        _page.views.append(popped)

    if _page.views:
        top_view = _page.views[-1]

        if not top_view.route:
            top_view.route = "/error"
        await _page.go_async(route=top_view.route)
        await top_view.update_async()
    await _page.update_async()
