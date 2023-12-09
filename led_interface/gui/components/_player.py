import flet as _flt

# TODO: implement control


class PlayerControls(_flt.UserControl):
    def __init__(self):
        super().__init__()

    def build(self):
        self.play_button = _flt.IconButton(
            icon=_flt.icons.PLAY_ARROW, on_click=self.on_play_click, tooltip="Play"
        )
        self.pause_button = _flt.IconButton(
            icon=_flt.icons.PAUSE, on_click=self.on_pause_click, tooltip="Pause"
        )
        self.stop_button = _flt.IconButton(
            icon=_flt.icons.STOP, on_click=self.on_stop_click, tooltip="Stop"
        )
        self.next_button = _flt.IconButton(
            icon=_flt.icons.SKIP_NEXT, on_click=self.on_next_click, tooltip="Next"
        )
        self.previous_button = _flt.IconButton(
            icon=_flt.icons.SKIP_PREVIOUS,
            on_click=self.on_previous_click,
            tooltip="Previous",
        )
        self.view = _flt.Row(
            controls=[
                self.previous_button,
                self.play_button,
                self.pause_button,
                self.stop_button,
                self.next_button,
            ],
            alignment=_flt.MainAxisAlignment.CENTER,
            expand=False,
        )
        return self.view

    async def on_play_click(self, e: _flt.ControlEvent) -> None:
        pass

    async def on_pause_click(self, e: _flt.ControlEvent) -> None:
        pass

    async def on_stop_click(self, e: _flt.ControlEvent) -> None:
        pass

    async def on_next_click(self, e: _flt.ControlEvent) -> None:
        pass

    async def on_previous_click(self, e: _flt.ControlEvent) -> None:
        pass
