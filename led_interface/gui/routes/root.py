import flet as _flt

import led_interface.gui._resize_handler as __GlobalResizeHandler
import led_interface.macros as __macros
from led_interface.gui.components import Playlist as __Playlist
from led_interface.gui.components._playlist_viewer import (
    GenericCommandConfigurator as __GenericCommandConfigurator,
)
from led_interface.gui.routes.ROUTES import ROOT_ROUTE
from led_interface.led_command_lib.led import AdvancedLedCurrent as __AdvancedLedCurrent

ROUTE: str = ROOT_ROUTE


def __construct_landing_page(page: _flt.Page) -> _flt.Column:
    top_bar: _flt.Control = _flt.Row(
        tight=True,
        height=0.1 * page.height,  # type: ignore due to incorrect typing in source
        controls=[_flt.Markdown(value="# MY HEADER AND NAVBAR GO HERE")],
    )

    playlist: __Playlist = __Playlist(
        edit_mode=True,
        tracks=[
            __macros.SetAllLedPWM(duty=100),  # type: ignore
            *__macros.SetAllLedPWM(duty=100),
        ],
    )

    right_side: _flt.Control = _flt.Column(
        # scroll=_flt.ScrollMode.HIDDEN,
        # height=page.height * 0.9,
        width=page.width * 0.49,
        # expand=True,
        tight=False,
        controls=[
            _flt.Markdown(value="## Hello World! :)"),
            _flt.ElevatedButton(
                text="Add Item",
                icon=_flt.icons.ADD,
                on_click=playlist._open_add_track_dialog,
            ),
            playlist,
        ],  # type: ignore
    )

    dut: _flt.Container = _flt.Container(
        content=__GenericCommandConfigurator(__AdvancedLedCurrent())
    )

    left_side: _flt.Control = _flt.Column(
        scroll=None,
        height=page.height * 0.9,
        width=page.width * 0.49,
        expand=True,
        controls=[_flt.Markdown(value="## Goodnight World! :)"), dut],
    )

    async def page_resize(e: _flt.ControlEvent) -> None:
        if e.page.route == "/":
            top_bar.height = e.page.height * 0.1
            left_side.height = right_side.height = e.page.height * 0.9
            left_side.width = e.page.width * 0.49
            right_side.width = e.page.width * 0.49
            if dut:
                dut.width = e.page.width * 0.48

            await top_bar.update_async()
            await left_side.update_async()
            await right_side.update_async()
            if dut:
                await dut.update_async()
        return

    __GlobalResizeHandler.add_resize_handler(
        event_id="main_page_resizer", handler=page_resize
    )

    return _flt.Column(
        expand=True,
        spacing=0,
        alignment=_flt.MainAxisAlignment.CENTER,
        controls=[
            top_bar,
            _flt.Row(
                spacing=0,
                expand=True,
                controls=[
                    left_side,
                    _flt.VerticalDivider(width=10),  # , color="white")
                    right_side,
                ],
            ),
        ],
    )


def create_view(page: _flt.Page) -> _flt.View:
    content_pane: _flt.Column = __construct_landing_page(page)
    root_view: _flt.View = _flt.View(
        route=ROUTE,
        controls=[
            _flt.Row(
                expand=True,
                controls=[content_pane],
            )
        ],
    )
    return root_view
