import asyncio
import logging
from typing import Optional

import flet as flt
import flet_fastapi
import uvicorn
from fastapi import FastAPI

import led_interface.gui._resize_handler as GlobalResizeHandler
import led_interface.macros as macros
from led_interface.gui._views import exit_view
from led_interface.gui.components import Playlist
from led_interface.gui.components._playlist_viewer import GenericCommandConfigurator
from led_interface.led_command_lib import configure_generic_commands
from led_interface.led_command_lib.led import LedCurrent

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)


async def _main(page: flt.Page, config_file: str = "./hw_config.toml") -> None:
    # page.window_width = 1000
    # await page.update_async()
    # print(page.width, page.window_width)
    # page.theme: flt.Theme = flt.Theme(color_scheme_seed="black")
    page.theme_mode = flt.ThemeMode.DARK
    GlobalResizeHandler._FLET_PAGE = page
    # TODO: implement proper page layout
    configure_generic_commands(config_file=config_file)
    page.on_resize = GlobalResizeHandler.global_resize_handler

    top_bar: flt.Control = flt.Row(
        tight=True,
        height=0.1 * page.height,  # type: ignore due to incorrect typing in source
        controls=[flt.Markdown(value="# MY HEADER AND NAVBAR GO HERE")],
    )

    playlist: Playlist = Playlist(
        tracks=[
            macros.SetAllLedPWM(duty=100),  # type: ignore
            *macros.SetAllLedPWM(duty=100),
        ]
    )

    right_side: flt.Control = flt.Column(
        # scroll=flt.ScrollMode.HIDDEN,
        # height=page.height * 0.9,
        width=page.width * 0.49,
        # expand=True,
        tight=False,
        controls=[
            flt.Markdown(value="## Hello World! :)"),
            flt.ElevatedButton(
                text="Add Item",
                icon=flt.icons.ADD,
                on_click=playlist._open_add_track_dialog,
                data=playlist.uuid,
            ),
            playlist,
        ],  # type: ignore
    )

    dut: flt.Container = flt.Container(
        content=GenericCommandConfigurator(LedCurrent()), width=100
    )

    left_side: flt.Control = flt.Column(
        scroll=None,
        height=page.height * 0.9,
        width=page.width * 0.49,
        controls=[flt.Markdown(value="## Goodnight World! :)"), dut],
    )

    async def page_resize(e: flt.ControlEvent) -> None:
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

    GlobalResizeHandler.add_resize_handler(
        event_id="main_page_resizer", handler=page_resize
    )

    root_view: flt.View = flt.View(
        route="/",
        controls=[
            flt.Column(
                expand=True,
                spacing=0,
                alignment=flt.MainAxisAlignment.CENTER,
                controls=[
                    top_bar,
                    flt.Row(
                        spacing=0,
                        expand=True,
                        controls=[
                            left_side,
                            flt.VerticalDivider(
                                width=10, color="white"
                            ),  # TODO: remove color
                            right_side,
                        ],
                    ),
                ],
            )
        ],
    )

    page.on_view_pop = exit_view

    page.views.append(root_view)
    await page.go_async(root_view.route)


def start_gui_as_standalone() -> None:
    loop = asyncio.get_event_loop()
    loop.run_until_complete(future=flt.app_async(target=_main))


def start_as_webserver(host: Optional[str] = None, port: int = 8001) -> None:
    app = FastAPI()

    @app.get("/hello")
    async def read_root():
        return {"Hello": "World"}

    flutter_app = flet_fastapi.app(_main)
    app.mount("/", flutter_app)

    if host:
        uvicorn.run(app, host=host, port=port)
    else:
        uvicorn.run(app, port=port)
