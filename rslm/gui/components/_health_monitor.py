# import asyncio as _asyncio
import uuid as _uuid

import flet as _flt

# from rslm.gui.backend import LED_BACKEND

# TODO: implement Health Monitor


class HealthMonitor(_flt.UserControl):
    def __init__(self):
        super().__init__()
        self.uuid: _uuid.UUID = _uuid.uuid4()

    def build(self) -> _flt.Container:
        content: _flt.Column = _flt.Column(
            controls=[
                _flt.Markdown(value="## RSLM - Health Monitor"),
                _flt.Text("To be implemented..."),
            ]
        )

        self.view: _flt.Container = _flt.Container(
            expand=True,
            content=content,
        )
        return self.view
