import asyncio
import logging
import typing as _tp
import uuid
from typing import Optional

import flet as flt
import flet_fastapi
import uvicorn
from fastapi import APIRouter

import led_interface.gui._resize_handler as GlobalResizeHandler
import led_interface.gui.backend as BACKEND
import led_interface.gui.rest_api as rest_api
import led_interface.gui.routes as routes
from led_interface.gui.routes import UPLOAD_DIR, exit_view, register_routes

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)

SECRET_KEY: str = str(uuid.uuid4())


async def build_app(page: flt.Page) -> None:
    await register_routes(page)


async def configure_flet_app(flt_page: _tp.Union[flt.Page, flt.ControlEvent]) -> None:
    if isinstance(flt_page, flt.Page):
        page: flt.Page = flt_page
    elif isinstance(flt_page, flt.ControlEvent):
        page: flt.Page = flt_page.page
    else:
        raise ValueError()

    page.theme_mode = flt.ThemeMode.DARK
    GlobalResizeHandler._FLET_PAGE = page
    page.expert_mode: bool = False  # type: ignore as the attribute does not exist yet
    page.on_resize = GlobalResizeHandler.global_resize_handler
    page.on_view_pop = exit_view
    await build_app(page)


async def _release_backend(flt_page: _tp.Union[flt.Page, flt.ControlEvent]) -> None:
    if not BACKEND.LED_BACKEND:
        return

    if isinstance(flt_page, flt.Page):
        page: flt.Page = flt_page
    elif isinstance(flt_page, flt.ControlEvent):
        page: flt.Page = flt_page.page
    else:
        raise ValueError()

    await BACKEND.LED_BACKEND.release(session_id=page.session_id)


async def _aquire_backend(page: flt.Page) -> bool:
    # TODO: block until backend is not used by another process
    assert BACKEND.LED_BACKEND

    if await BACKEND.LED_BACKEND.aquire(session_id=page.session_id):
        return True

    if page.controls:
        page.controls.clear()

    async def __retry(e: flt.ControlEvent):
        if await _aquire_backend(e.page):
            return await configure_flet_app(e.page)

    await page.add_async(
        flt.Column(
            [
                flt.Text(
                    "Unable to connect to the backend as it is being used by somebody else. Try again?"
                ),
                flt.ElevatedButton(text="Yes", on_click=__retry),
            ],
            horizontal_alignment=flt.CrossAxisAlignment.START,
            expand=True,
        ),
    )
    return False


async def configure_backend(
    page: flt.Page, config_file_path: str = "./hw_config.toml", simulation: bool = True
) -> None:
    if not BACKEND.LED_BACKEND:
        BACKEND.configure_backend(
            config_file=config_file_path, simulate_hardware=simulation
        )


async def _main(page: flt.Page, config_file: str = "./hw_config.toml") -> None:
    await configure_backend(page, config_file)
    page.on_close = _release_backend
    page.on_disconnect = _release_backend
    page.on_logout = _release_backend
    if await _aquire_backend(page):
        await configure_flet_app(page)


def start_gui_as_standalone() -> None:
    routes.runs_as_webapp = False
    loop = asyncio.get_event_loop()
    loop.run_until_complete(
        future=flt.app_async(target=_main, upload_dir=UPLOAD_DIR)
    )  # type: ignore


def start_as_webserver(host: Optional[str] = None, port: int = 8001) -> None:
    routes.runs_as_webapp = True
    app: APIRouter = rest_api.api

    flutter_app = flet_fastapi.app(_main, upload_dir=UPLOAD_DIR, secret_key=SECRET_KEY)
    app.mount("/gui/", flutter_app)

    if host:
        uvicorn.run(app, host=host, port=port)
    else:
        uvicorn.run(app, port=port)
