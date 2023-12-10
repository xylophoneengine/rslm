# import asyncio

import uuid as _uuid

import flet as _flt

import led_interface.gui._resize_handler as __GlobalResizeHandler
from led_interface.gui.backend import LED_BACKEND
from led_interface.gui.components._player import PlayerControls
from led_interface.gui.components._playlist_viewer import Playlist


def create_view(page: _flt.Page, route: str) -> _flt.View:
    assert LED_BACKEND
    playlist = Playlist(
        group=str(_uuid.uuid4()), edit_mode=False, title="Currently playing:"
    )

    playlist_container = _flt.Container(
        content=playlist,
        width=page.width * 0.9,
        height=page.height * 0.9,
    )

    button_container = _flt.Container(
        content=PlayerControls(playlist=playlist),
        width=page.width * 0.9,
        height=page.height * 0.1,
    )

    content = _flt.Row(
        expand=True,
        alignment=_flt.MainAxisAlignment.START,
        controls=[
            _flt.Row(
                expand=True,
                alignment=_flt.MainAxisAlignment.CENTER,
                controls=[
                    _flt.Column(
                        # expand=True,
                        controls=[playlist_container, button_container],
                        alignment=_flt.MainAxisAlignment.START,
                    ),
                ],
            )
        ],
    )

    view: _flt.View = _flt.View(
        route=route,
        controls=[content],
    )

    async def page_resize(e: _flt.ControlEvent) -> None:
        if e.page.route == view.route:
            playlist_container.width = e.page.width * 0.9
            playlist_container.height = e.page.height * 0.9

            button_container.width = e.page.width * 0.9
            button_container.height = e.page.height * 0.1
            await playlist_container.update_async()
            await button_container.update_async()
        return

    __GlobalResizeHandler.add_resize_handler(
        event_id="playground_page_resizer", handler=page_resize
    )

    return view
