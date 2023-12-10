import flet as _flt

import led_interface.gui._resize_handler as __GlobalResizeHandler
from led_interface.gui.components._playlist_loader import PlaylistPicker
from led_interface.gui.components._playlist_viewer import Playlist


# TODO: download playlist feature
async def __on_click_save(e: _flt.ControlEvent):
    # file_picker: _flt.FilePicker = _flt.FilePicker()
    # e.page.overlay.append(file_picker)
    # await e.page.update_async()
    # await file_picker.save_file_async(
    #     dialog_title="Save Playlist.",
    #     allowed_extensions=["xml"],
    # )
    # page: _flt.Page = e.page
    raise NotImplementedError()


def create_view(page: _flt.Page, route: str) -> _flt.View:
    pick_files_dialog = PlaylistPicker()
    playlist_viewer = Playlist()

    playlist_container = _flt.Container(
        content=playlist_viewer,
        width=page.width * 0.9,
        height=page.height * 0.9,
    )

    button_container = _flt.Container(
        content=_flt.Row(
            [
                pick_files_dialog,
                _flt.ElevatedButton(
                    text="Add Command to Playlist.",
                    on_click=playlist_viewer._open_add_track_dialog,
                ),
                _flt.ElevatedButton(
                    text="Save the Playlist.",
                    on_click=__on_click_save,
                ),
            ]
        ),
        width=page.width * 0.9,
        height=page.height * 0.1,
    )

    async def __playlist_chosen(e: _flt.ControlEvent):
        await playlist_viewer.reset(e)
        if pick_files_dialog.playlist:
            await playlist_viewer.add_cmds(pick_files_dialog.playlist)
            await playlist_viewer.track_column.update_async()

    pick_files_dialog.on_change = __playlist_chosen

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
                        controls=[button_container, playlist_container],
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
