import logging

import flet as flt

import led_interface.gui._resize_handler as GlobalResizeHandler
from led_interface.gui.components import Playlist
from led_interface.led_command_lib import configure_generic_commands

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)


def _main(page: flt.Page, config_file: str = "./hw_config.toml") -> None:
    configure_generic_commands(config_file=config_file)
    page.on_resize = GlobalResizeHandler.global_resize_handler
    # page.scroll = flt.ScrollMode.ALWAYS

    # page.window_min_height = page.height = 500

    top_bar: flt.Control = flt.Row(
        expand=True,
        tight=True,
        height=0.2 * page.height,  # type: ignore due to incorrect typing in source
        controls=[flt.Markdown(value="# MY HEADER AND NAVBAR GO HERE")],
    )

    left_side: flt.Control = flt.Column(
        expand=True,
        tight=True,
        scroll=flt.ScrollMode.ADAPTIVE,
        height=page.height,
        controls=[flt.Markdown(value="## Hello World! :)"), Playlist(page=page)],
    )
    right_side: flt.Control = flt.Column(
        expand=True,
        scroll=None,
        height=page.height,
        controls=[
            flt.Markdown(value="## Goodnight World! :)"),
            # flt.Column(expand=True, controls=[flt.Container(expand=True)]),
            # flt.Markdown(value="## Goodnight World! :)"),
        ],
    )

    def page_resize(e: flt.ControlEvent):
        top_bar.height = e.page.height * 0.2
        left_side.height = right_side.height = e.page.height * 0.8
        e.page.update()

    GlobalResizeHandler.add_resize_handler("main_page_resizer", page_resize)

    page.add(top_bar)
    page.add(flt.Row(controls=[left_side, flt.VerticalDivider(), right_side]))


def start_gui() -> None:
    flt.app(target=_main)
