import asyncio
import logging
from typing import Optional

import flet as flt
import flet_fastapi
import uvicorn
from fastapi import FastAPI

import led_interface.gui._resize_handler as GlobalResizeHandler
from led_interface.gui._views import exit_view
from led_interface.gui.routes.route_management import (  # create_monitoring_view,; create_root_view,
    register_routes,
)
from led_interface.led_command_lib import configure_generic_commands

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)


def configure_flet_app(page: flt.Page):
    # set up flet app
    page.theme_mode = flt.ThemeMode.DARK
    GlobalResizeHandler._FLET_PAGE = page
    page.expert_mode: bool = False  # type: ignore as the attribute does not exist yet
    page.on_resize = GlobalResizeHandler.global_resize_handler
    page.on_view_pop = exit_view


def configure_backend(config_file_path: str):
    configure_generic_commands(config_file=config_file_path)


async def _main(page: flt.Page, config_file: str = "./hw_config.toml") -> None:
    configure_backend(config_file)
    configure_flet_app(page)
    await register_routes(page)


def start_gui_as_standalone() -> None:
    loop = asyncio.get_event_loop()
    loop.run_until_complete(future=flt.app_async(target=_main))  # type: ignore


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
