import flet as _flt

import led_interface.macros as __macros
from led_interface.gui.components import Playlist as __Playlist


def create_view(page: _flt.Page, route: str) -> _flt.View:
    playlist: __Playlist = __Playlist(
        edit_mode=False,
        tracks=[
            __macros.SetAllLedPWM(duty=100),  # type: ignore
            *__macros.SetAllLedPWM(duty=100),
        ],
    )

    view: _flt.View = _flt.View(
        route=route,
        controls=[
            _flt.Row(
                expand=True,
                controls=[
                    _flt.Column(
                        expand=True,
                        controls=[
                            _flt.Text("TODO: Implement Monitoring"),
                            _flt.Text("Sample non editable playlist here:"),
                            _flt.TextButton(
                                text="Highlight a track",
                                on_click=playlist.tracks[1].toggle_highlight,
                            ),
                            _flt.TextButton(
                                text="Clear the playlist",
                                on_click=playlist.reset,
                            ),
                            playlist,
                        ],
                    ),
                ],
            )
        ],
    )
    return view
